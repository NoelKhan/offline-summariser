"""End to end through real Whisper and ffmpeg on the bundled samples (ci/e2e.sh sets OSUM_E2E=1)."""

import json
import os
from pathlib import Path

import pytest

from offline_summariser import cli

pytestmark = pytest.mark.skipif(os.environ.get("OSUM_E2E") != "1", reason="set OSUM_E2E=1 (ci/e2e.sh)")
SAMPLES = Path(__file__).resolve().parents[1] / "samples"
FAST = ["--engine", "extractive", "--whisper-model", "tiny", "-q"]


def test_talk_is_transcribed_and_action_items_found(tmp_path):
    assert cli.main([str(SAMPLES / "team-sync-talk.m4a"), "-o", str(tmp_path)] + FAST) == 0
    data = json.loads((tmp_path / "team-sync-talk.json").read_text())
    text = " ".join(s["text"] for s in data["sections"])
    assert "Lantern" in text and "Dana" in text and "Marco" in text
    assert 80 < data["duration"] < 100 and len(data["outline"]) >= 2
    assert any("Thursday" in a for a in data["action_items"])
    assert data["outline"][1]["start"] > 0


def test_video_slides_are_detected_with_their_speech(tmp_path):
    assert cli.main([str(SAMPLES / "how-it-works.mp4"), "-o", str(tmp_path), "--ocr", "none"] + FAST) == 0
    data = json.loads((tmp_path / "how-it-works.json").read_text())
    starts = [o["start"] for o in data["outline"]]
    assert len(starts) == 5 and starts == sorted(starts)
    assert all(o["image"] and (tmp_path / o["image"]).is_file() for o in data["outline"])
    assert "merged" in data["sections"][3]["text"].lower()
    assert "data:image/jpeg;base64," in (tmp_path / "how-it-works.html").read_text()


def test_scanned_pdf_sample_is_ocred(tmp_path):
    from offline_summariser import ocr, pdf

    if ocr.backend() is None or pdf.rasteriser() is None:
        pytest.skip("needs an OCR backend (make setup-ocr) and a page renderer")
    assert (
        cli.main([str(SAMPLES / "garden-handbook-scan.pdf"), "-o", str(tmp_path), "--engine", "extractive", "-q"]) == 0
    )
    data = json.loads((tmp_path / "garden-handbook-scan.json").read_text())
    assert data["title"].startswith("Riverside Community Garden")
    assert [s["page"] for s in data["sections"]] == [1, 2, 3]
    assert any(n.startswith("pages 1, 2, 3 read with") for n in data["notes"]) and data["summary"]
