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
