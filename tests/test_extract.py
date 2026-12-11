import pytest

from offline_summariser import extract, ocr, pdf
from offline_summariser.pdf import write_image_pdf, write_pdf

# A 32x16 greyscale JPEG header: enough for write_image_pdf, never decoded in these tests.
TINY_JPEG = b"\xff\xd8\xff\xc0\x00\x0b\x08\x00\x10\x00\x20\x01\x01\x11\x00\xff\xd9"


@pytest.fixture(autouse=True)
def no_real_ocr(monkeypatch):
    """Unit tests never run real OCR or pdftoppm; the OCR tests below install fakes."""
    monkeypatch.setattr(ocr, "backend", lambda prefer="auto": None)


def fake_scanner(monkeypatch, text_by_page):
    """Fake pdftoppm and OCR: rasterise writes 'p<N>' into the PNG, OCR maps it to text."""
    seen = []

    def rasterise(path, page, dest, dpi=150):
        seen.append(page)
        open(dest, "w").write("p%d" % page)
        return dest

    monkeypatch.setattr(pdf, "rasteriser", lambda: "fake")
    monkeypatch.setattr(pdf, "rasterise", rasterise)
    monkeypatch.setattr(ocr, "backend", lambda prefer="auto": ("fakeocr", lambda p: text_by_page[open(p).read()]))
    return seen


PAGE = """<html><head><title> My  Page </title><script>var x = "not text";</script></head><body>
<nav><a>Home</a><a>About</a></nav>
<p>Intro <b>bold</b> words.</p>
<h2>First part</h2><p>Alpha one.</p><ul><li>item a</li><li>item b</li></ul>
<h2>Second part</h2><p>Beta two.</p>
<aside><h3>Related</h3><p>skip me</p></aside><footer>footer text</footer></body></html>"""


def test_detect_kind_by_extension():
    assert extract.detect_kind("a/b.MP3") == "audio"
    assert extract.detect_kind("talk.mov") == "video"
    assert extract.detect_kind("x.htm") == "html"
    with pytest.raises(extract.UnsupportedInput):
        extract.detect_kind("archive.zip")


def test_html_keeps_article_text_and_headings_only():
    title, sections = extract.html_sections(PAGE)
    assert title == "My Page"
    assert [s.title for s in sections] == ["", "First part", "Second part"]
    assert sections[0].text == "Intro bold words."
    assert sections[1].text == "Alpha one.\n\nitem a\n\nitem b"
    joined = " ".join(s.text for s in sections)
    for gone in ("not text", "Home", "skip me", "Related", "footer"):
        assert gone not in joined


def test_markdown_headings_become_sections(tmp_path):
    f = tmp_path / "notes.md"
    f.write_text("Preamble line.\n\n# Big\nBody one.\n\n## Small ##\nBody two.\n")
    doc = extract.load(str(f))
    assert [(s.title, s.text) for s in doc.sections] == [
        ("", "Preamble line."),
        ("Big", "Body one."),
        ("Small", "Body two."),
    ]
    assert doc.title == "Big" and doc.kind == "text"


def test_plain_text_is_packed_into_sections_of_about_the_target_size():
    paras = ["p%d " % i + "x" * 500 for i in range(6)]
    sections = extract.pack(paras, target=1200)
    assert [s.text.count("\n\n") + 1 for s in sections] == [2, 2, 2]


def test_subtitle_cues_are_dropped(tmp_path):
    f = tmp_path / "talk.srt"
    f.write_text("1\n00:00:01,000 --> 00:00:03,000\nHello there.\n\n2\n00:00:04,000 --> 00:00:05,000\nBye now.\n")
    assert extract.load(str(f)).text == "Hello there.\n\nBye now."


def test_pdf_pages_become_sections_and_title_comes_from_first_line(tmp_path):
    f = tmp_path / "h.pdf"
    write_pdf(str(f), [[("h1", "Handbook"), ("p", "Page one.")], [("p", "Page two.")]])
    doc = extract.load(str(f))
    assert doc.kind == "pdf" and doc.title == "Handbook"
    assert [(s.page, s.title) for s in doc.sections] == [(1, "Page 1"), (2, "Page 2")]
    assert doc.notes and doc.notes[0].startswith("text extracted with")


def test_scanned_pages_are_ocred(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    write_image_pdf(str(f), [TINY_JPEG, TINY_JPEG])
    monkeypatch.setattr(pdf, "read_pages", lambda p: (["", " "], "pdftotext"))
    seen = fake_scanner(monkeypatch, {"p1": "Scanned Handbook\nFirst page words.", "p2": "Second page words here."})
    doc = extract.load(str(f))
    assert seen == [1, 2] and doc.title == "Scanned Handbook"
    assert [s.page for s in doc.sections] == [1, 2]
    assert doc.notes == ["text extracted with pdftotext", "pages 1, 2 read with fakeocr OCR"]


def test_text_pages_are_not_ocred(tmp_path, monkeypatch):
    f = tmp_path / "mixed.pdf"
    write_pdf(str(f), [[("p", "A page with plenty of real text on it.")], [("p", "")]])
    real = "A page with plenty of real text on it."
    monkeypatch.setattr(pdf, "read_pages", lambda p: ([real, ""], "pdftotext"))
    seen = fake_scanner(monkeypatch, {"p2": "Words from the scanned second page."})
    doc = extract.load(str(f))
    assert seen == [2]
    assert [s.text for s in doc.sections] == [real, "Words from the scanned second page."]
    assert doc.notes[-1] == "page 2 read with fakeocr OCR"


def test_no_ocr_backend_keeps_the_note(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    write_image_pdf(str(f), [TINY_JPEG])
    monkeypatch.setattr(pdf, "read_pages", lambda p: ([""], "pdftotext"))
    monkeypatch.setattr(pdf, "rasteriser", lambda: "pdftoppm")
    doc = extract.load(str(f))
    assert doc.sections == []
    assert "page 1 with no text layer not read: needs an OCR backend (make setup-ocr)" in doc.notes
    assert doc.notes[-1].startswith("no text found")


def test_no_renderer_is_named_too(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    write_image_pdf(str(f), [TINY_JPEG])
    monkeypatch.setattr(pdf, "read_pages", lambda p: ([""], "pdftotext"))
    fake_scanner(monkeypatch, {})
    monkeypatch.setattr(pdf, "rasteriser", lambda: None)
    assert "page 1 with no text layer not read: needs pdftoppm (poppler)" in extract.load(str(f)).notes


def test_ocr_none_skips_scanned_pages(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    write_image_pdf(str(f), [TINY_JPEG])
    monkeypatch.setattr(pdf, "read_pages", lambda p: ([""], "pdftotext"))
    seen = fake_scanner(monkeypatch, {"p1": "never read"})
    assert extract.load(str(f), ocr="none").sections == [] and seen == []


def test_builtin_reader_ocrs_every_page_of_a_pure_scan(tmp_path, monkeypatch):
    f = tmp_path / "scan.pdf"
    write_image_pdf(str(f), [TINY_JPEG] * 3)
    monkeypatch.setattr(pdf, "read_pages", lambda p: ([], "builtin"))
    monkeypatch.setattr(pdf.shutil, "which", lambda _name: None)  # count pages without pdfinfo
    seen = fake_scanner(monkeypatch, {"p%d" % i: "Text of scanned page %d." % i for i in (1, 2, 3)})
    doc = extract.load(str(f))
    assert seen == [1, 2, 3] and len(doc.sections) == 3


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract.load(str(tmp_path / "nope.txt"))
