import json

from offline_summariser import report


def result(image=None):
    return {
        "tool": "offline-summariser 0.1.0", "generated": "2026-01-01T00:00:00Z", "source": "talk.mp4",
        "kind": "video", "title": "A <talk>", "duration": 75.0, "engine": "extractive", "words": 9,
        "chunks": [{"index": 0, "label": "0:00-1:15", "chars": 40}], "headline": "h",
        "summary": "It is about things & stuff.", "key_points": ["One"], "action_items": ["Sam will ship it"],
        "outline": [{"title": "Slide 1", "headline": "", "start": 0.0, "end": 30.0, "page": None, "image": image,
                     "words": 4},
                    {"title": "", "headline": "Wrap up", "start": 30.0, "end": 75.0, "page": None, "image": None,
                     "words": 5}],
        "partials": [], "notes": ["2 slides detected"], "seconds": {"summary": 0.1, "outline": 0.1},
        "sections": [{"title": "Slide 1", "start": 0.0, "end": 30.0, "page": None, "text": "Hello and welcome all."},
                     {"title": "", "start": 30.0, "end": 75.0, "page": None, "text": "Sam will ship it soon."}],
    }  # fmt: skip


def test_labels_and_positions():
    assert report.where({"start": 65}) == "1:05" and report.where({"page": 3}) == "p. 3" and report.where({}) == ""
    assert report.label({"title": "Slide 2", "headline": "Map"}) == "Slide 2: Map"
    assert report.label({"title": "", "headline": ""}) == "(untitled)"


def test_writes_three_files_and_copies_slide_frames(tmp_path):
    img = tmp_path / "slide-001.jpg"
    img.write_bytes(b"\xff\xd8fakejpeg")
    paths = report.write(result(str(img)), tmp_path / "out", "talk")
    md, html = paths["md"].read_text(), paths["html"].read_text()
    data = json.loads(paths["json"].read_text())
    assert "## Action items\n\n- [ ] Sam will ship it" in md
    assert "- **0:30** Wrap up" in md and "![Slide 1](talk-slides/slide-001.jpg)" in md
    assert "## Transcript" in md and "**0:00 Slide 1**" in md
    assert data["outline"][0]["image"] == "talk-slides/slide-001.jpg"
    assert (tmp_path / "out" / "talk-slides" / "slide-001.jpg").is_file()
    assert "data:image/jpeg;base64," in html and "A &lt;talk&gt;" in html and "things &amp; stuff" in html


def test_html_is_self_contained(tmp_path):
    html = report.to_html(result())
    assert html.startswith("<!DOCTYPE html>") and "prefers-color-scheme:dark" in html
    for external in ('src="http', 'href="http', "<link", "<script"):
        assert external not in html


def test_no_action_items_says_so():
    r = result()
    r["action_items"] = []
    assert "_None stated._" in report.to_markdown(r, {})
