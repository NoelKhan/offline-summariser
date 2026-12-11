import pytest

from offline_summariser import extract
from offline_summariser.pdf import write_pdf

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


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        extract.load(str(tmp_path / "nope.txt"))
