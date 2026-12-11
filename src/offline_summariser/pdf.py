"""PDF text in and out, standard library only.

`read_pages` uses poppler's pdftotext when it is installed (it handles real-world PDFs), then
pypdf if that is importable, then a small built-in reader. The built-in reader understands the
plain text operators that simple PDFs use (including the ones `write_pdf` makes); it is a
fallback, not a general PDF parser.

`rasterise` renders one page to PNG for OCR: poppler's pdftoppm when installed, else macOS
Quartz (present after `make setup-ocr`).

`write_pdf` makes a small text-only PDF, which is how the bundled sample is built;
`write_image_pdf` wraps JPEG pages into a PDF with no text layer, like a scan.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import zlib
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

# ---------------------------------------------------------------- reading


def read_pages(path: str) -> Tuple[List[str], str]:
    """Return (pages, reader) where reader names what extracted the text."""
    if shutil.which("pdftotext"):
        out = subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", path, "-"], capture_output=True)
        if out.returncode == 0:
            pages = out.stdout.decode("utf-8", "replace").split("\f")
            if pages and not pages[-1].strip():
                pages.pop()
            return [_tidy(p) for p in pages], "pdftotext"
    try:
        from pypdf import PdfReader  # optional

        return [_tidy(p.extract_text() or "") for p in PdfReader(path).pages], "pypdf"
    except ImportError:
        pass
    with open(path, "rb") as f:
        return builtin_pages(f.read()), "builtin"


def _tidy(text: str) -> str:
    lines = [re.sub(r"[ \t]{2,}", " ", ln).strip() for ln in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


_STREAM = re.compile(rb"<<(.*?)>>\s*stream\r?\n(.*?)\r?\nendstream", re.S)


def builtin_pages(data: bytes) -> List[str]:
    """One string per content stream that draws text, in file order."""
    pages = []
    for m in _STREAM.finditer(data):
        head, body = m.group(1), m.group(2)
        if b"/FlateDecode" in head:
            try:
                body = zlib.decompress(body)
            except zlib.error:
                continue
        if b"BT" not in body:
            continue
        text = content_text(body.decode("latin-1"))
        if text.strip():
            pages.append(_tidy(text))
    return pages


_TOKEN = re.compile(r"\((?:\\.|[^\\)])*\)|<[0-9A-Fa-f\s]*>|\[|\]|[^\s()<>\[\]]+", re.S)


def _pdf_string(tok: str) -> str:
    if tok.startswith("<"):
        hexs = re.sub(r"\s", "", tok[1:-1])
        return bytes.fromhex(hexs + "0" * (len(hexs) % 2)).decode("latin-1")
    body = tok[1:-1]
    escapes = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "(": "(", ")": ")", "\\": "\\"}
    return re.sub(r"\\([0-7]{1,3}|.)", lambda m: escapes.get(m.group(1)) or chr(int(m.group(1), 8)), body)


def content_text(content: str) -> str:
    """Text shown by Tj, TJ, ' and " operators; T*, Td, TD, Tm and ET start new lines."""
    out: List[str] = []
    operands: List[str] = []
    in_array = False
    for tok in _TOKEN.findall(content):
        if tok == "[":
            in_array, operands = True, []
        elif tok == "]":
            in_array = False
        elif tok[0] in "(<":
            operands.append(_pdf_string(tok))
        elif in_array:
            continue  # kerning numbers inside TJ arrays
        else:
            _apply(tok, operands, out)
            if not _is_number(tok):
                operands = []
    return "".join(out)


def _is_number(tok: str) -> bool:
    return re.fullmatch(r"[-+]?(\d+\.?\d*|\.\d+)", tok) is not None


def _apply(op: str, operands: List[str], out: List[str]) -> None:
    if op in ("Tj", "TJ"):
        out.append("".join(operands))
    elif op in ("'", '"'):
        out.append("\n" + "".join(operands))
    elif op in ("T*", "Td", "TD", "Tm", "ET"):
        if out and not out[-1].endswith("\n"):
            out.append("\n")


def page_count(path: str) -> int:
    """Pages in the file: pdfinfo when installed, else a count of /Type /Page objects."""
    if shutil.which("pdfinfo"):
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True, errors="replace")
        m = re.search(r"^Pages:\s+(\d+)", out.stdout, re.M)
        if out.returncode == 0 and m:
            return int(m.group(1))
    with open(path, "rb") as f:
        return len(re.findall(rb"/Type\s*/Page(?![A-Za-z])", f.read()))


# ---------------------------------------------------------------- rasterising (for OCR)


class RasteriseError(Exception):
    pass


def _quartz_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("Quartz") is not None


def rasteriser() -> Optional[str]:
    """Name of the page renderer `rasterise` will use, or None when there is none."""
    if shutil.which("pdftoppm"):
        return "pdftoppm"
    return "quartz" if _quartz_available() else None


def rasterise(path: str, page: int, dest: str, dpi: int = 150) -> Path:
    """Render 1-based `page` of `path` to the PNG `dest` and return its path."""
    out = Path(dest)
    which = rasteriser()
    if which == "pdftoppm":
        stem = str(out.with_suffix(""))
        res = subprocess.run(
            ["pdftoppm", "-r", str(dpi), "-png", "-singlefile", "-f", str(page), "-l", str(page), path, stem],
            capture_output=True,
            text=True,
        )
        if res.returncode != 0 or not Path(stem + ".png").is_file():
            raise RasteriseError("pdftoppm failed on page %d: %s" % (page, res.stderr.strip()[:200]))
        if Path(stem + ".png") != out:
            Path(stem + ".png").replace(out)
        return out
    if which == "quartz":
        _quartz_render(path, page, str(out), dpi)
        return out
    raise RasteriseError("no page renderer: install poppler (pdftoppm) or run `make setup-ocr`")


def _quartz_render(path: str, page: int, dest: str, dpi: int) -> None:
    import Quartz  # pyobjc, macOS only; imported lazily
    from Foundation import NSURL

    doc = Quartz.CGPDFDocumentCreateWithURL(NSURL.fileURLWithPath_(path))
    pg = Quartz.CGPDFDocumentGetPage(doc, page) if doc is not None else None
    if pg is None:
        raise RasteriseError("Quartz cannot open page %d of %s" % (page, path))
    box = Quartz.CGPDFPageGetBoxRect(pg, Quartz.kCGPDFMediaBox)
    scale = dpi / 72.0
    w, h = int(box.size.width * scale), int(box.size.height * scale)
    ctx = Quartz.CGBitmapContextCreate(
        None, w, h, 8, 0, Quartz.CGColorSpaceCreateDeviceRGB(), Quartz.kCGImageAlphaPremultipliedLast
    )
    Quartz.CGContextSetRGBFillColor(ctx, 1, 1, 1, 1)
    Quartz.CGContextFillRect(ctx, Quartz.CGRectMake(0, 0, w, h))
    Quartz.CGContextScaleCTM(ctx, scale, scale)
    Quartz.CGContextTranslateCTM(ctx, -box.origin.x, -box.origin.y)
    Quartz.CGContextDrawPDFPage(ctx, pg)
    img = Quartz.CGBitmapContextCreateImage(ctx)
    target = Quartz.CGImageDestinationCreateWithURL(NSURL.fileURLWithPath_(dest), "public.png", 1, None)
    Quartz.CGImageDestinationAddImage(target, img, None)
    if not Quartz.CGImageDestinationFinalize(target):
        raise RasteriseError("Quartz could not write %s" % dest)


# ---------------------------------------------------------------- writing

Line = Tuple[str, str]  # (style, text): style is "h1", "h2" or "p"
_SIZES = {"h1": 20, "h2": 14, "p": 11}
_WRAP = {"h1": 48, "h2": 70, "p": 92}


def _wrap(text: str, width: int) -> List[str]:
    lines, cur = [], ""
    for word in text.split():
        if cur and len(cur) + 1 + len(word) > width:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word).strip()
    return lines + ([cur] if cur else [])


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _page_stream(lines: Sequence[Line]) -> bytes:
    ops, y = ["BT"], 790
    for style, text in lines:
        size = _SIZES[style]
        font = "F2" if style != "p" else "F1"
        y -= 10 if style != "p" else 2
        for part in _wrap(text, _WRAP[style]) or [""]:
            y -= size + 4
            ops.append("/%s %d Tf 1 0 0 1 56 %d Tm (%s) Tj" % (font, size, y, _esc(part)))
        y -= 6
    ops.append("ET")
    return "\n".join(ops).encode("latin-1", "replace")


def write_pdf(path: str, pages: Sequence[Sequence[Line]], title: str = "") -> None:
    """A text-only A4 PDF, one content stream per page, Flate-compressed."""
    objs: List[bytes] = []
    n = len(pages)
    kids = " ".join("%d 0 R" % (5 + 2 * i) for i in range(n))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(("<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, n)).encode())
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>")
    for i, lines in enumerate(pages):
        body = zlib.compress(_page_stream(lines))
        objs.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R "
                "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>" % (6 + 2 * i)
            ).encode()
        )
        objs.append(_stream(body, b"/Filter /FlateDecode"))
    _finish(path, objs, title)


def _stream(body: bytes, extra: bytes = b"") -> bytes:
    return b"<< /Length %d %s >>\nstream\n" % (len(body), extra) + body + b"\nendstream"


def jpeg_info(data: bytes) -> Tuple[int, int, int]:
    """(width, height, colour components) from a JPEG's start-of-frame marker."""
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker, length = data[i + 1], int.from_bytes(data[i + 2 : i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return (
                int.from_bytes(data[i + 7 : i + 9], "big"),
                int.from_bytes(data[i + 5 : i + 7], "big"),
                data[i + 9],
            )
        i += 2 + length
    raise ValueError("not a JPEG (no start-of-frame marker)")


def write_image_pdf(path: str, jpegs: Sequence[bytes], title: str = "") -> None:
    """An A4 PDF with one full-page JPEG per page and no text layer, like a scanned document."""
    objs: List[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    kids = []
    for jpg in jpegs:
        w, h, comps = jpeg_info(jpg)
        space = b"/DeviceGray" if comps == 1 else b"/DeviceRGB"
        objs.append(
            _stream(jpg, b"/Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace %s "
                    b"/BitsPerComponent 8 /Filter /DCTDecode" % (w, h, space))
        )  # fmt: skip
        img = len(objs)
        objs.append(_stream(b"q 595 0 0 842 0 0 cm /Im0 Do Q"))
        content = len(objs)
        objs.append(
            (
                "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R "
                "/Resources << /XObject << /Im0 %d 0 R >> >> >>" % (content, img)
            ).encode()
        )
        kids.append("%d 0 R" % len(objs))
    objs[1] = ("<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(kids), len(kids))).encode()
    _finish(path, objs, title)


def _finish(path: str, objs: List[bytes], title: str) -> None:
    info = ""
    if title:
        objs.append(("<< /Title (%s) >>" % _esc(title)).encode("latin-1", "replace"))
        info = " /Info %d 0 R" % len(objs)
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, obj in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + obj + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    out += ("trailer\n<< /Size %d /Root 1 0 R%s >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, info, xref)).encode()
    with open(path, "wb") as f:
        f.write(bytes(out))
