"""Map-reduce over a Document: summarise each chunk, then merge the notes until one remains.

An engine has three methods: map(text, ctx), reduce(partials, ctx) and headlines(texts, ctx).
Both llm.Ollama and extractive.Extractive implement them, so the pipeline is the same.
"""

from __future__ import annotations

import re
import time
from pathlib import Path
from datetime import datetime, timezone
from typing import Callable, List, Optional

from . import __version__
from .chunk import DEFAULT_CHARS, batches, chunk
from .llm import render_partial
from .model import Document, Section

KIND_WORD = {
    "text": "text document",
    "html": "web page",
    "pdf": "PDF document",
    "image": "scanned image",
    "audio": "recorded talk",
    "video": "video",
}
_GENERIC = re.compile(r"^(page|slide) \d+$", re.I)

Progress = Callable[[str], None]


class EmptyInput(Exception):
    pass


def reduce_all(partials: List[dict], engine, ctx: dict, limit: int = DEFAULT_CHARS, say: Progress = print) -> dict:
    """Merge partial notes in rounds, each group fitting in `limit` characters, until one is left."""
    rounds = 0
    while len(partials) > 1:
        texts = [render_partial(i + 1, p) for i, p in enumerate(partials)]
        if sum(len(t) for t in texts) <= limit:
            say("reduce: merging %d notes" % len(partials))
            return engine.reduce(partials, ctx)
        groups = batches(texts, limit, most=len(texts))
        if len(groups) == len(partials):  # every note alone is too big: merge pairs anyway
            groups = [list(range(i, min(i + 2, len(partials)))) for i in range(0, len(partials), 2)]
        rounds += 1
        say("reduce round %d: %d notes -> %d" % (rounds, len(partials), len(groups)))
        partials = [engine.reduce([partials[i] for i in g], ctx) if len(g) > 1 else partials[g[0]] for g in groups]
    return partials[0]


def needs_headline(sec: Section) -> bool:
    return bool(sec.text.strip()) and (not sec.title or bool(_GENERIC.match(sec.title)))


def outline(doc: Document, engine, ctx: dict, limit: int = DEFAULT_CHARS) -> List[dict]:
    """One entry per section with text; sections without a real heading get one from the engine."""
    todo = [i for i, s in enumerate(doc.sections) if needs_headline(s)]
    texts = [doc.sections[i].text for i in todo]
    for group in batches(texts, limit):
        heads = engine.headlines([texts[j] for j in group], ctx)
        for j, h in zip(group, heads):
            doc.sections[todo[j]].headline = h
    return [
        {
            "title": s.title,
            "headline": s.headline,
            "start": s.start,
            "end": s.end,
            "page": s.page,
            "image": s.image,
            "words": len(s.text.split()),
        }
        for s in doc.sections
        if s.text.strip() or s.title
    ]


def summarise(doc: Document, engine, chunk_chars: int = DEFAULT_CHARS, say: Optional[Progress] = None) -> dict:
    say = say or (lambda _msg: None)
    if not doc.text.strip():
        raise EmptyInput("no text found in %s" % doc.source)
    t0 = time.time()
    chunks = chunk(doc, chunk_chars)
    ctx = {"kind": KIND_WORD.get(doc.kind, doc.kind), "title": doc.title, "parts": len(chunks)}
    partials = []
    for c in chunks:
        say("map %d/%d (%s, %d chars)" % (c.index + 1, len(chunks), c.label, len(c.text)))
        partials.append(engine.map(c.text, dict(ctx, part=c.index + 1)))
    final = reduce_all(partials, engine, ctx, chunk_chars, say) if len(partials) > 1 else dict(partials[0])
    t_sum = time.time()
    say("outline: %d sections" % len(doc.sections))
    out = outline(doc, engine, ctx, max(chunk_chars, DEFAULT_CHARS))  # headings see 1,200 chars a passage
    t_end = time.time()
    notes = list(doc.notes)
    title = doc.title
    if title == Path(doc.source).stem and final.get("headline"):
        title = final["headline"]  # a file name is a poor title; media files rarely carry a better one
    if getattr(engine, "fallbacks", 0):
        notes.append("%d model replies were not usable JSON; those steps used the extractive engine" % engine.fallbacks)
    return {
        "tool": "offline-summariser %s" % __version__,
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": Path(doc.source).name,
        "kind": doc.kind,
        "title": title,
        "duration": doc.duration,
        "engine": engine.name,
        "words": len(doc.text.split()),
        "chunks": [{"index": c.index, "label": c.label, "chars": len(c.text)} for c in chunks],
        "headline": final.get("headline", ""),
        "summary": final["summary"],
        "key_points": final["key_points"],
        "action_items": final["action_items"],
        "outline": out,
        "partials": partials if len(partials) > 1 else [],
        "notes": notes,
        "seconds": {"summary": round(t_sum - t0, 1), "outline": round(t_end - t_sum, 1)},
        "sections": [
            {"title": s.title, "start": s.start, "end": s.end, "page": s.page, "text": s.text} for s in doc.sections
        ],
    }
