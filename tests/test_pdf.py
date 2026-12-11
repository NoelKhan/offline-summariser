import pytest

from offline_summariser import pdf


def test_write_then_builtin_read_round_trips(tmp_path):
    out = tmp_path / "x.pdf"
    pdf.write_pdf(str(out), [[("h1", "Title (draft)"), ("p", "First page text.")], [("p", "Second page.")]], "T")
    data = out.read_bytes()
    assert data.startswith(b"%PDF-1.4") and data.rstrip().endswith(b"%%EOF")
    assert pdf.builtin_pages(data) == ["Title (draft)\nFirst page text.", "Second page."]


def test_long_paragraphs_wrap_onto_several_lines(tmp_path):
    out = tmp_path / "w.pdf"
    pdf.write_pdf(str(out), [[("p", "word " * 60)]])
    (page,) = pdf.builtin_pages(out.read_bytes())
    assert len(page.splitlines()) > 2 and page.split() == ["word"] * 60


def test_content_text_handles_tj_arrays_hex_and_escapes():
    content = "BT /F1 12 Tf 72 700 Td [(Hel) -20 (lo)] TJ T* <576f726c64> Tj 0 -14 Td (a\\(b\\)\\\\c) Tj ET"
    assert pdf.content_text(content).split("\n")[:3] == ["Hello", "World", "a(b)\\c"]


def test_read_pages_falls_back_to_builtin_without_pdftotext(tmp_path, monkeypatch):
    out = tmp_path / "f.pdf"
    pdf.write_pdf(str(out), [[("p", "Only page.")]])
    monkeypatch.setattr(pdf.shutil, "which", lambda _name: None)
    monkeypatch.setitem(__import__("sys").modules, "pypdf", None)  # make the optional import fail
    pages, reader = pdf.read_pages(str(out))
    assert (pages, reader) == (["Only page."], "builtin")


TINY_JPEG = b"\xff\xd8\xff\xe0\x00\x04\x00\x00\xff\xc0\x00\x0b\x08\x00\x10\x00\x20\x03\x01\x11\x00\xff\xd9"


def test_jpeg_info_reads_the_frame_header_past_other_markers():
    assert pdf.jpeg_info(TINY_JPEG) == (32, 16, 3)


def test_image_pdf_has_pages_but_no_text(tmp_path, monkeypatch):
    out = tmp_path / "scan.pdf"
    pdf.write_image_pdf(str(out), [TINY_JPEG, TINY_JPEG])
    data = out.read_bytes()
    assert b"/Subtype /Image /Width 32 /Height 16 /ColorSpace /DeviceRGB" in data
    assert pdf.builtin_pages(data) == []
    monkeypatch.setattr(pdf.shutil, "which", lambda _name: None)
    assert pdf.page_count(str(out)) == 2


def test_rasterise_without_any_renderer_says_what_to_install(tmp_path, monkeypatch):
    monkeypatch.setattr(pdf, "rasteriser", lambda: None)
    with pytest.raises(pdf.RasteriseError, match="pdftoppm.*make setup-ocr"):
        pdf.rasterise(str(tmp_path / "x.pdf"), 1, str(tmp_path / "x.png"))
