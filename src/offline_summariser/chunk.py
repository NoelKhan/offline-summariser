"""Split a Document into chunks small enough for one model call (the "map" half of map-reduce)."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional

from .model import Document, Section, fmt_ts

DEFAULT_CHARS = 6000  # about 1,500 tokens: leaves room for the prompt and the reply in an 8k context

_SENT = re.compile(r"(?<=[.!?])\s+(?=[\"'A-Z0-9\[(])")


@dataclass
class Chunk:
    index: int
    text: str
    sections: List[int] = field(default_factory=list)
    start: Optional[float] = None
    end: Optional[float] = None

    @property
    def label(self) -> str:
        if self.start is not None:
            return "%s-%s" % (fmt_ts(self.start), fmt_ts(self.end))
        return "sections %d-%d" % (self.sections[0] + 1, self.sections[-1] + 1) if self.sections else ""


def sentences(text: str) -> List[str]:
    return [s.strip() for s in _SENT.split(" ".join(text.split())) if s.strip()]


def section_text(sec: Section) -> str:
    """What the model sees for one section: its position, its title, then its text."""
    head = []
    if sec.start is not None:
        head.append("[%s]" % fmt_ts(sec.start))
    if sec.title:
        head.append(sec.title)
    return (" ".join(head) + "\n" if head else "") + sec.text


def _pieces(text: str, limit: int) -> List[str]:
    """Cut one over-long text at sentence ends (or hard, for a sentence longer than limit)."""
    out, cur = [], ""
    for s in sentences(text):
        while len(s) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(s[:limit])
            s = s[limit:]
        if cur and len(cur) + 1 + len(s) > limit:
            out.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    return out + ([cur] if cur else [])


def chunk(doc: Document, limit: int = DEFAULT_CHARS) -> List[Chunk]:
    """Pack whole sections into chunks of at most `limit` characters, in order."""
    chunks: List[Chunk] = []

    def add(text: str, idx: int, sec: Section) -> None:
        c = chunks[-1] if chunks else None
        if c is None or len(c.text) + 2 + len(text) > limit:
            c = Chunk(index=len(chunks), text="", start=sec.start)
            chunks.append(c)
        c.text = (c.text + "\n\n" + text).strip()
        if idx not in c.sections:
            c.sections.append(idx)
        c.end = sec.end if sec.end is not None else c.end

    for i, sec in enumerate(doc.sections):
        text = section_text(sec)
        if not sec.text.strip():
            continue
        if len(text) <= limit:
            add(text, i, sec)
        else:
            for piece in _pieces(text, limit):
                add(piece, i, sec)
    return chunks


def batches(items: List[str], limit: int = DEFAULT_CHARS, most: int = 8) -> List[List[int]]:
    """Group item indexes so each group's text fits in `limit` characters and holds at most `most` items."""
    groups: List[List[int]] = []
    size = 0
    for i, text in enumerate(items):
        if not groups or len(groups[-1]) >= most or size + len(text) > limit:
            groups.append([])
            size = 0
        groups[-1].append(i)
        size += len(text)
    return groups
