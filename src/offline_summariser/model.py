"""The document every extractor produces and every later step consumes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import List, Optional


@dataclass
class Section:
    """One stretch of the input: a heading's text, a PDF page, a time window or a slide.

    start/end are seconds for audio and video, None for documents. `title` is the heading the
    input itself gave (empty when it gave none); the outline step may fill `headline` later.
    """

    text: str
    title: str = ""
    start: Optional[float] = None
    end: Optional[float] = None
    page: Optional[int] = None
    image: Optional[str] = None  # a slide's thumbnail, as a path to a JPEG
    headline: str = ""


@dataclass
class Document:
    source: str
    kind: str  # text, html, pdf, image, audio, video
    title: str
    sections: List[Section] = field(default_factory=list)
    duration: Optional[float] = None
    notes: List[str] = field(default_factory=list)  # what the extractor wants the reader to know

    @property
    def text(self) -> str:
        return "\n\n".join(s.text for s in self.sections if s.text.strip())

    @property
    def timed(self) -> bool:
        return any(s.start is not None for s in self.sections)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["text"] = self.text
        return d


def fmt_ts(seconds: Optional[float]) -> str:
    """12.4 -> '0:12', 3725 -> '1:02:05'."""
    if seconds is None:
        return ""
    s = max(0, int(round(seconds)))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return "%d:%02d:%02d" % (h, m, sec) if h else "%d:%02d" % (m, sec)
