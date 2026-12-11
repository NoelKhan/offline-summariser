import json
from pathlib import Path

from offline_summariser import cli

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
DOWN = ["--ollama-url", "http://127.0.0.1:9"]  # nothing listens there


def test_extractive_run_on_the_html_sample(tmp_path, capsys):
    assert (
        cli.main([str(SAMPLES / "rainwater-tank-guide.html"), "-o", str(tmp_path), "--engine", "extractive", "-q"]) == 0
    )
    data = json.loads((tmp_path / "rainwater-tank-guide.json").read_text())
    assert data["title"] == "Building a timber stand for a rainwater tank | Backyard Builds"
    assert data["engine"] == "extractive" and data["kind"] == "html"
    assert [o["title"] for o in data["outline"]] == [
        "Building a timber stand for a rainwater tank", "Planning and materials", "Building the frame",
        "Testing and safety", "What we would do differently",
    ]  # fmt: skip
    assert "analytics" not in json.dumps(data["sections"])
    assert (tmp_path / "rainwater-tank-guide.html").is_file() and (tmp_path / "rainwater-tank-guide.md").is_file()


def test_pdf_sample_finds_its_action_items(tmp_path):
    assert cli.main([str(SAMPLES / "garden-handbook.pdf"), "-o", str(tmp_path), "--engine", "extractive", "-q"]) == 0
    data = json.loads((tmp_path / "garden-handbook.json").read_text())
    assert data["title"].startswith("Riverside Community Garden")
    assert len(data["outline"]) == 3 and all(o["headline"] for o in data["outline"])
    assert any("tool log" in a for a in data["action_items"])


def test_auto_engine_falls_back_when_ollama_is_down(tmp_path, capsys):
    assert cli.main([str(SAMPLES / "rainwater-tank-guide.html"), "-o", str(tmp_path)] + DOWN) == 0
    assert "using the extractive engine" in capsys.readouterr().err


def test_forced_ollama_engine_reports_the_error(tmp_path, capsys):
    assert cli.main([str(SAMPLES / "rainwater-tank-guide.html"), "-o", str(tmp_path), "--engine", "ollama"] + DOWN) == 1
    assert "Ollama unreachable" in capsys.readouterr().err


def test_unsupported_and_missing_files_fail_without_stopping_others(tmp_path, capsys):
    bad = tmp_path / "x.zip"
    bad.write_bytes(b"PK")
    args = [str(bad), str(tmp_path / "missing.txt"), str(SAMPLES / "rainwater-tank-guide.html")]
    assert cli.main(args + ["-o", str(tmp_path / "out"), "--engine", "extractive", "-q"]) == 1
    err = capsys.readouterr().err
    assert "don't know how to read x.zip" in err and "missing.txt" in err
    assert (tmp_path / "out" / "rainwater-tank-guide.json").is_file()


def test_doctor_and_usage(capsys):
    assert cli.main(["--doctor"] + DOWN) == 0
    out = capsys.readouterr().out
    assert "ollama     --" in out and "ffmpeg" in out
    assert cli.main([]) == 2
