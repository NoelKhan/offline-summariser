"""The no-model engine: frequency-scored sentences and rule-based action items.

It needs nothing installed, so it is what tests and CI use, and what runs when Ollama is down.
It quotes the input rather than paraphrasing it, so treat its output as a draft.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Dict, List

from .chunk import sentences

STOP = set(
    """a about above after again against all also am an and any are as at be because been before being below
    between both but by can could did do does doing down during each few for from further had has have having he
    her here hers him his how i if in into is it its itself just let me more most my no nor not now of off on once
    only or other our ours out over own same she should so some such than that the their theirs them then there
    these they this those through to too under until up very was we were what when where which while who whom why
    will with would you your yours okay ok so um uh like really going get got thing things lot""".split()
)

_ACTION = re.compile(
    r"\b(action item|todo|to-do|follow[- ]up|next step|deadline|due|we need to|needs? to|must|should|"
    r"(?:i|we|you|they|\w+) will|(?:i|we)'ll|let's|let us|please|remember to|make sure|by (?:monday|tuesday|"
    r"wednesday|thursday|friday|saturday|sunday|tomorrow|next week|the end of))\b",
    re.I,
)
_WORD = re.compile(r"[a-z][a-z'-]+")


def words(text: str) -> List[str]:
    return [w for w in _WORD.findall(text.lower()) if w not in STOP and len(w) > 2]


def _scores(sents: List[str]) -> List[float]:
    freq = Counter(w for s in sents for w in words(s))
    top = max(freq.values()) if freq else 1
    out = []
    for s in sents:
        ws = words(s)
        out.append(sum(freq[w] / top for w in ws) / (len(ws) ** 0.5) if ws else 0.0)
    return out


def top_sentences(text: str, n: int) -> List[str]:
    """The n best-scoring sentences, kept in their original order."""
    sents = [s for s in sentences(text) if 25 <= len(s) <= 400]
    if not sents:
        return [t for t in sentences(text)][:n]
    scores = _scores(sents)
    best = sorted(range(len(sents)), key=lambda i: -scores[i])[:n]
    return [sents[i] for i in sorted(best)]


def action_items(text: str, most: int = 8) -> List[str]:
    seen, out = set(), []
    for s in sentences(text):
        if _ACTION.search(s) and 15 <= len(s) <= 300:
            key = " ".join(words(s))
            if key and key not in seen:
                seen.add(key)
                out.append(s)
    return out[:most]


def headline(text: str, most: int = 8) -> str:
    """A short label: the best sentence, cut to `most` words."""
    best = top_sentences(text, 1)
    ws = (best[0] if best else text).split()
    out = " ".join(ws[:most]).rstrip(",.;:")
    return out + ("…" if len(ws) > most else "")


def summarise(text: str, n_summary: int = 3, n_points: int = 6) -> Dict[str, object]:
    summary = top_sentences(text, n_summary)
    points = [s for s in top_sentences(text, n_summary + n_points) if s not in summary][:n_points]
    return {
        "headline": headline(text),
        "summary": " ".join(summary),
        "key_points": points or summary,
        "action_items": action_items(text),
    }


class Extractive:
    name = "extractive"

    def map(self, text: str, ctx: dict) -> dict:
        return summarise(text)

    def reduce(self, partials: List[dict], ctx: dict) -> dict:
        joined = " ".join(p["summary"] for p in partials)
        points = " ".join(" ".join(p["key_points"]) for p in partials)
        out = summarise(joined + " " + points, n_summary=4, n_points=8)
        acts: List[str] = []
        for p in partials:
            acts += [a for a in p["action_items"] if a not in acts]
        out["action_items"] = acts[:12]
        return out

    def headlines(self, texts: List[str], ctx: dict) -> List[str]:
        return [headline(t) for t in texts]
