"""Turn an input file into a Document: pick the extractor by file type."""

from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable, Dict, List, Optional

from .model import Document, Section

KINDS: Dict[str, str] = {}
for _kind, _exts in {
    "text": ".txt .md .markdown .rst .srt .vtt .log .csv",
    "html": ".html .htm .xhtml",
    "pdf": ".pdf",
    "image": ".png .jpg .jpeg .tif .tiff .bmp .gif .webp .heic",
    "audio": ".wav .mp3 .m4a .aac .flac .ogg .opus .aiff .aif .wma",
    "video": ".mp4 .mov .mkv .webm .avi .m4v",
}.items():
    for _e in _exts.split():
        KINDS[_e] = _kind

PARA_TARGET = 1200  # characters per section when the input has no headings of its own


class UnsupportedInput(Exception):
    pass


def detect_kind(path: str) -> str:
    kind = KINDS.get(Path(path).suffix.lower())
    if not kind:
        raise UnsupportedInput(
            "don't know how to read %s (supported: %s)" % (Path(path).name, ", ".join(sorted(KINDS)))
        )
    return kind


def load(path: str, **opts) -> Document:
    """Extract any supported file. opts go to the media and image extractors."""
    kind = detect_kind(path)
    if not Path(path).is_file():
        raise FileNotFoundError(path)
    if kind in ("audio", "video", "image"):
        from . import media  # lazy: pulls in Whisper and ffmpeg helpers

        return media.load(path, kind, **opts)
    if kind == "pdf":
        return load_pdf(path, ocr=opts.get("ocr", "auto"))
    reader: Callable[[str], Document] = {"text": load_text, "html": load_html}[kind]
    return reader(path)


# ---------------------------------------------------------------- plain text and Markdown

_MD_HEADING = re.compile(r"^(#{1,3})\s+(.+?)\s*#*\s*$")
_SUBTITLE_CUE = re.compile(r"^(\d+|WEBVTT.*|[\d:.,]+\s+-->\s+[\d:.,]+.*)$")


def paragraphs(text: str) -> List[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def pack(paras: List[str], target: int = PARA_TARGET) -> List[Section]:
    """Group paragraphs into sections of about `target` characters."""
    sections: List[Section] = []
    cur: List[str] = []
    for p in paras:
        if cur and sum(len(c) for c in cur) + len(p) > target:
            sections.append(Section(text="\n\n".join(cur)))
            cur = []
        cur.append(p)
    if cur:
        sections.append(Section(text="\n\n".join(cur)))
    return sections


def split_headings(text: str) -> List[Section]:
    """Markdown-style sections; text before the first heading is its own untitled section."""
    sections: List[Section] = []
    title, body = "", []
    for line in text.splitlines():
        m = _MD_HEADING.match(line)
        if m:
            if title or "".join(body).strip():
                sections.append(Section(text="\n".join(body).strip(), title=title))
            title, body = m.group(2).strip(), []
        else:
            body.append(line)
    if title or "".join(body).strip():
        sections.append(Section(text="\n".join(body).strip(), title=title))
    return sections


def load_text(path: str) -> Document:
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    if Path(path).suffix.lower() in (".srt", ".vtt"):
        raw = "\n".join(ln for ln in raw.splitlines() if not _SUBTITLE_CUE.match(ln.strip()))
    sections = split_headings(raw)
    if not any(s.title for s in sections):
        sections = pack(paragraphs(raw))
    title = next((s.title for s in sections if s.title), "") or Path(path).stem.replace("-", " ").replace("_", " ")
    return Document(source=str(path), kind="text", title=title, sections=sections)


# ---------------------------------------------------------------- HTML

_SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "svg", "form", "template", "iframe"}
_BLOCK = {"p", "div", "li", "br", "tr", "section", "article", "blockquote", "pre", "dd", "dt", "figcaption", "td"}
_HEAD = {"h1", "h2", "h3"}


class _Html(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.sections: List[Section] = [Section(text="")]
        self._skip = 0
        self._in_title = False
        self._heading: Optional[List[str]] = None
        self._buf: List[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in _SKIP:
            self._skip += 1
        elif tag == "title":
            self._in_title = True
        elif tag in _HEAD and not self._skip:
            self._flush()
            self._heading = []
        elif tag in _BLOCK:
            self._buf.append("\n")

    def handle_endtag(self, tag):
        if tag in _SKIP and self._skip:
            self._skip -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in _HEAD and self._heading is not None:
            self.sections.append(Section(text="", title=" ".join("".join(self._heading).split())))
            self._heading = None
        elif tag in _BLOCK:
            self._buf.append("\n")

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        elif self._skip:
            return
        elif self._heading is not None:
            self._heading.append(data)
        else:
            self._buf.append(data)

    def _flush(self):
        # Each block element becomes its own paragraph; inline tags never break a line.
        lines = (" ".join(ln.split()) for ln in "".join(self._buf).split("\n"))
        text = "\n\n".join(ln for ln in lines if ln)
        self.sections[-1].text = "\n\n".join(x for x in (self.sections[-1].text, text) if x)
        self._buf = []

    def done(self) -> List[Section]:
        self._flush()
        return [s for s in self.sections if s.text or s.title]


def html_sections(markup: str):
    p = _Html()
    p.feed(markup)
    p.close()
    return " ".join(p.title.split()), p.done()


def load_html(path: str) -> Document:
    title, sections = html_sections(Path(path).read_text(encoding="utf-8", errors="replace"))
    title = title or next((s.title for s in sections if s.title), "") or Path(path).stem
    return Document(source=str(path), kind="html", title=title, sections=sections)


# ---------------------------------------------------------------- PDF


MIN_PAGE_CHARS = 20  # a page with less extracted text than this is treated as a scan


def load_pdf(path: str, ocr: str = "auto") -> Document:
    from .pdf import page_count, read_pages

    pages, reader = read_pages(path)
    if reader == "builtin" and not any(p.strip() for p in pages):
        pages = [""] * page_count(path)  # the built-in reader can't tell pages apart; only all-empty is safe
    scanned = [i for i, t in enumerate(pages) if len(t.strip()) < MIN_PAGE_CHARS]
    notes = ["text extracted with %s" % reader]
    if scanned and ocr != "none":
        notes += _ocr_pages(path, pages, scanned, ocr)
    sections = [Section(text=t, title="Page %d" % (i + 1), page=i + 1) for i, t in enumerate(pages) if t.strip()]
    first = next((ln.strip() for s in sections for ln in s.text.splitlines() if ln.strip()), "")
    doc = Document(source=str(path), kind="pdf", title=first[:90] or Path(path).stem, sections=sections)
    doc.notes.extend(notes)
    if not sections:
        doc.notes.append("no text found: the PDF has no text layer and OCR read nothing")
    return doc


def _ocr_pages(path: str, pages: List[str], scanned: List[int], prefer: str) -> List[str]:
    """OCR the given 0-based pages in place; return the notes to add."""
    import tempfile

    from . import ocr as ocr_mod
    from . import pdf as pdf_mod
    from .paths import data_dir

    be, renderer = ocr_mod.backend(prefer), pdf_mod.rasteriser()
    if be is None or renderer is None:
        missing = [m for m, ok in (("an OCR backend (make setup-ocr)", be), ("pdftoppm (poppler)", renderer)) if not ok]
        return ["%s with no text layer not read: needs %s" % (_pages_label(scanned), " and ".join(missing))]
    name, fn = be
    done, failed = [], []
    work = data_dir() / "tmp"  # page images stay inside the project, then go
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        for i in scanned:
            try:
                png = pdf_mod.rasterise(path, i + 1, str(Path(tmp) / ("p%d.png" % (i + 1))))
                text = fn(str(png)).strip()
            except (OSError, pdf_mod.RasteriseError):
                failed.append(i)
                continue
            if len(text) > len(pages[i].strip()):
                pages[i] = text
                done.append(i)
    notes = []
    if done:
        notes.append("%s read with %s OCR" % (_pages_label(done), name))
    if failed:
        notes.append("OCR failed on %s" % _pages_label(failed))
    return notes


def _pages_label(idx: List[int]) -> str:
    """[0] -> 'page 1'; [0, 1, 4] -> 'pages 1, 2, 5'; more than six -> '12 pages'."""
    if len(idx) == 1:
        return "page %d" % (idx[0] + 1)
    if len(idx) > 6:
        return "%d pages" % len(idx)
    return "pages " + ", ".join(str(i + 1) for i in idx)
