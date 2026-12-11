import json

import pytest

from offline_summariser import media

SEGS = [
    {"start": 0.0, "end": 4.0, "text": "Welcome to the talk."},
    {"start": 4.5, "end": 9.0, "text": "First we cover extraction."},
    {"start": 9.5, "end": 14.0, "text": "Then the map step."},
    {"start": 30.0, "end": 36.0, "text": "Finally the report."},
]


def test_auto_window_aims_for_about_eight_entries():
    assert media.auto_window(60) == 30 and media.auto_window(1200) == 150 and media.auto_window(36000) == 300


def test_windows_cut_at_segment_boundaries():
    secs = media.windows(SEGS, window=9)
    assert [(s.start, s.end) for s in secs] == [(0.0, 9.0), (9.5, 14.0), (30.0, 36.0)]
    assert secs[0].text == "Welcome to the talk. First we cover extraction."


def test_slide_starts_drop_changes_too_close_together_or_at_the_end():
    assert media.slide_starts([3.0, 5.0, 12.0, 13.0, 39.5], duration=40, min_gap=4) == [0.0, 5.0, 12.0]


def test_per_slide_assigns_segments_by_midpoint():
    secs = media.per_slide([0.0, 9.0, 20.0], SEGS, duration=40)
    assert [s.text for s in secs] == [
        "Welcome to the talk. First we cover extraction.",
        "Then the map step.",
        "Finally the report.",
    ]
    assert [(s.start, s.end, s.title) for s in secs] == [
        (0.0, 9.0, "Slide 1"),
        (9.0, 20.0, "Slide 2"),
        (20.0, 40, "Slide 3"),
    ]


def frame(rgb, changed=0):
    px = [rgb] * (media.DIFF_W * media.DIFF_H)
    for i in range(changed):
        px[i] = (255 - rgb[0], 255 - rgb[1], 255 - rgb[2])
    return bytes(c for p in px for c in p)


@pytest.mark.parametrize("use_numpy", [True, False])
def test_change_score_is_percent_of_changed_pixels(monkeypatch, use_numpy):
    if not use_numpy:
        monkeypatch.setitem(__import__("sys").modules, "numpy", None)
    n = media.DIFF_W * media.DIFF_H
    assert media.change_score(frame((10, 20, 30)), frame((10, 20, 30))) == 0
    assert abs(media.change_score(frame((10, 20, 30)), frame((10, 20, 30), changed=n // 10)) - 10) < 0.1
    # two colours with the same gray level still count as a change
    assert media.change_score(frame((200, 40, 40)), frame((40, 120, 40))) == 100


def test_scene_changes_from_frames():
    seq = [(0, frame((0, 0, 0))), (1, frame((0, 0, 0))), (2, frame((90, 0, 0))), (3, frame((90, 0, 0), changed=5))]
    assert media.scene_changes("x.mp4", threshold=2.0, _frames=seq) == [2]


def test_load_audio_uses_the_transcript(tmp_path):
    f = tmp_path / "talk.wav"
    f.write_bytes(b"RIFF")
    doc = media.load_audio(str(f), window=9, _transcribe=lambda p, m: SEGS)
    assert doc.kind == "audio" and doc.duration == 36.0 and len(doc.sections) == 3
    assert doc.notes == ["transcribed with Whisper base"]


class FakeModel:
    def __init__(self):
        self.calls = 0

    def transcribe(self, path, **kw):
        self.calls += 1
        assert kw["fp16"] is False
        return {"segments": [{"start": 0.123, "end": 1.0, "text": " Hi. "}, {"start": 1, "end": 2, "text": " "}]}


def test_transcribe_caches_per_file_and_model(tmp_path, monkeypatch):
    monkeypatch.setenv("OSUM_DATA_DIR", str(tmp_path))
    monkeypatch.setattr(media, "_need", lambda tool: tool)
    f = tmp_path / "a.wav"
    f.write_bytes(b"audio")
    model = FakeModel()
    assert media.transcribe(str(f), "tiny", _load=lambda name, root: model) == [
        {"start": 0.12, "end": 1.0, "text": "Hi."}
    ]
    assert media.transcribe(str(f), "tiny", _load=lambda name, root: model) == [
        {"start": 0.12, "end": 1.0, "text": "Hi."}
    ]
    assert model.calls == 1
    (cached,) = (tmp_path / "cache").glob("*-whisper-tiny.json")
    assert json.loads(cached.read_text())[0]["text"] == "Hi."


def test_images_need_an_ocr_backend(tmp_path, monkeypatch):
    monkeypatch.setattr(media.ocr_mod, "backend", lambda prefer="auto": None)
    with pytest.raises(media.MediaError, match="OCR"):
        media.load_image(str(tmp_path / "x.png"))


def test_images_with_ocr_become_text(tmp_path, monkeypatch):
    monkeypatch.setattr(media.ocr_mod, "backend", lambda prefer="auto": ("fake", lambda p: "Line one\nLine two"))
    doc = media.load_image(str(tmp_path / "x.png"))
    assert doc.text == "Line one\nLine two" and doc.notes == ["text read with fake OCR"]
