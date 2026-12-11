"""The Ollama engine: prompts for map, reduce and outline headings, with JSON replies.

Every reply is cached on disk by (model, prompt, options), so a rerun with the same input and
settings is instant and repeatable. A reply that is not usable JSON falls back to the
extractive engine for that one step, and the report says so.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import List, Optional

from . import extractive
from .ollama import Client
from .paths import data_dir

DEFAULT_MODEL = "mistral:7b-instruct"
OPTIONS = {"temperature": 0.2, "num_ctx": 8192, "seed": 7}

MAP_PROMPT = """You are summarising part {part} of {parts} of a {kind} titled "{title}".
Read the text and reply with JSON only, in this shape:
{{"headline": "3-8 word heading for this part",
  "summary": "2-4 plain sentences on what this part says",
  "key_points": ["short factual point", "..."],
  "action_items": ["task, decision to act on, or deadline the text states, with its owner if named"]}}
Rules: use only facts in the text. 2-6 key points. Use [] for action_items when the text states none.
Do not invent names, numbers or dates.

TEXT:
{text}
"""

REDUCE_PROMPT = """These are notes on consecutive parts of a {kind} titled "{title}".
Combine them into one summary of the whole thing. Reply with JSON only, in this shape:
{{"headline": "3-8 word title for the whole input",
  "summary": "one paragraph of 3-6 sentences",
  "key_points": ["the 4-8 most important points, no repeats"],
  "action_items": ["every distinct action item from the notes, merged where they repeat"]}}
Use only what the notes say.

NOTES:
{notes}
"""

HEADINGS_PROMPT = """Give each numbered passage from a {kind} titled "{title}" a short heading of 3-8 words
that says what it is about. Reply with JSON only: {{"headings": ["...", "..."]}} with exactly {n} heading(s),
one per passage, in order.

{passages}
"""


class Ollama:
    def __init__(self, model: str = DEFAULT_MODEL, client: Optional[Client] = None, cache: bool = True):
        self.model = model
        self.client = client or Client()
        self.cache = cache
        self.name = "ollama:%s" % model
        self.fallbacks = 0
        self._ex = extractive.Extractive()

    # -- plumbing

    def ask(self, prompt: str) -> str:
        key = hashlib.sha256(json.dumps([self.model, prompt, OPTIONS]).encode()).hexdigest()[:24]
        path = data_dir() / "cache" / "llm" / (key + ".txt")
        if self.cache and path.is_file():
            return path.read_text()
        reply = self.client.generate(self.model, prompt, options=OPTIONS, json_mode=True)
        if self.cache:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(reply)
        return reply

    def _json(self, prompt: str) -> Optional[dict]:
        return parse_json(self.ask(prompt))

    # -- the three steps

    def map(self, text: str, ctx: dict) -> dict:
        got = clean_partial(self._json(MAP_PROMPT.format(text=text, **ctx)))
        if got is None:
            self.fallbacks += 1
            return self._ex.map(text, ctx)
        return got

    def reduce(self, partials: List[dict], ctx: dict) -> dict:
        notes = "\n\n".join(render_partial(i + 1, p) for i, p in enumerate(partials))
        got = clean_partial(self._json(REDUCE_PROMPT.format(notes=notes, **ctx)))
        if got is None:
            self.fallbacks += 1
            return self._ex.reduce(partials, ctx)
        return got

    def headlines(self, texts: List[str], ctx: dict) -> List[str]:
        passages = "\n\n".join("%d. %s" % (i + 1, " ".join(t.split())[:1200]) for i, t in enumerate(texts))
        got = self._json(HEADINGS_PROMPT.format(passages=passages, n=len(texts), **ctx)) or {}
        heads = got.get("headings") if isinstance(got, dict) else None
        if not isinstance(heads, list) or len(heads) < len(texts):
            self.fallbacks += 1
            return self._ex.headlines(texts, ctx)
        # Extra headings happen (a model may split one passage in two): keep the first n.
        return [_one_line(h) or extractive.headline(t) for h, t in zip(heads, texts)]


def render_partial(n: int, p: dict) -> str:
    lines = ["Part %d: %s" % (n, p.get("headline", "")), p["summary"]]
    lines += ["- " + k for k in p["key_points"]]
    lines += ["- ACTION: " + a for a in p["action_items"]]
    return "\n".join(lines)


def parse_json(reply: str) -> Optional[dict]:
    """The first JSON object in a reply, tolerating code fences and chatter around it."""
    text = re.sub(r"^```(?:json)?|```$", "", reply.strip(), flags=re.M).strip()
    start = text.find("{")
    if start < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        return None
    return obj if isinstance(obj, dict) else None


def _one_line(x) -> str:
    if isinstance(x, dict):  # some models wrap each item: {"point": "..."}
        x = next((v for v in x.values() if isinstance(v, str)), "")
    return " ".join(str(x).split()).strip(" -*•")


def _str_list(x) -> List[str]:
    if isinstance(x, str):
        x = [x]
    if not isinstance(x, list):
        return []
    out = []
    for item in x:
        s = _one_line(item)
        if s and s.lower() not in ("none", "n/a", "no action items") and s not in out:
            out.append(s)
    return out


def clean_partial(obj: Optional[dict]) -> Optional[dict]:
    """Coerce a model reply into {headline, summary, key_points, action_items}, or None if unusable."""
    if not obj:
        return None
    summary = obj.get("summary")
    if isinstance(summary, list):
        summary = " ".join(_one_line(s) for s in summary)
    summary = " ".join(str(summary or "").split())
    if not summary:
        return None
    return {
        "headline": _one_line(obj.get("headline", "")),
        "summary": summary,
        "key_points": _str_list(obj.get("key_points")),
        "action_items": _str_list(obj.get("action_items")),
    }
