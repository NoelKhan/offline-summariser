"""Audio, video and image inputs.

Audio: Whisper segments (cached per file and model, as in selftape-coach), grouped into time
windows. Video: the same transcript, plus slide changes found by comparing small frames; each slide
becomes a section holding the speech while it was on screen (the idea behind
video-slide-transcript-app, without OpenCV). Images: OCR, when an OCR backend is installed.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Callable, Dict, List, Optional

from . import ocr as ocr_mod
from .model import Document, Section
from .paths import data_dir

Segment = Dict[str, float]  # {"start": s, "end": s, "text": str}


class MediaError(Exception):
    pass


def _sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def _need(tool: str) -> str:
    exe = shutil.which(tool)
    if not exe:
        raise MediaError("%s is not installed; audio and video need it (brew install ffmpeg)" % tool)
    return exe


# ---------------------------------------------------------------- transcription


def _whisper_load(name: str, download_root: str):
    try:
        import whisper  # lazy: only transcription needs torch
    except ImportError as e:
        raise MediaError("openai-whisper is not installed: run `make setup-whisper`") from e
    return whisper.load_model(name, download_root=download_root)


def transcribe(path: str, model: str = "base", _load: Optional[Callable] = None) -> List[Segment]:
    """Whisper segments for a media file. Weights live in .data/models; results in .data/cache."""
    cache = data_dir() / "cache" / ("%s-whisper-%s.json" % (_sha(path), model))
    if cache.is_file():
        return json.loads(cache.read_text())
    _need("ffmpeg")
    models = data_dir() / "models"
    models.mkdir(parents=True, exist_ok=True)
    m = (_load or _whisper_load)(model, str(models))
    result = m.transcribe(path, fp16=False, condition_on_previous_text=False, verbose=None)
    segs = [
        {"start": round(float(s["start"]), 2), "end": round(float(s["end"]), 2), "text": s["text"].strip()}
        for s in result.get("segments", [])
        if s.get("text", "").strip()
    ]
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(segs, indent=1))
    return segs


def auto_window(duration: float) -> float:
    """Outline granularity: about eight entries, each 30 s to 5 min long."""
    return float(min(300, max(30, round(duration / 8 / 10) * 10)))


def windows(segments: List[Segment], window: Optional[float] = None) -> List[Section]:
    """Group segments into sections of about `window` seconds, cut at segment boundaries."""
    if not window:
        window = auto_window(segments[-1]["end"] if segments else 0)
    sections: List[Section] = []
    cur: List[Segment] = []
    for seg in segments:
        if cur and seg["start"] - cur[0]["start"] >= window:
            sections.append(_section(cur))
            cur = []
        cur.append(seg)
    if cur:
        sections.append(_section(cur))
    return sections


def _section(segs: List[Segment]) -> Section:
    return Section(text=" ".join(s["text"] for s in segs), start=segs[0]["start"], end=segs[-1]["end"])


# ---------------------------------------------------------------- probing and slides


def probe(path: str) -> dict:
    exe = _need("ffprobe")
    out = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration:stream=codec_type", "-of", "json", path],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0:
        raise MediaError("ffprobe could not read %s: %s" % (path, out.stderr.strip()[:200]))
    info = json.loads(out.stdout or "{}")
    types = {s.get("codec_type") for s in info.get("streams", [])}
    return {"duration": float(info.get("format", {}).get("duration") or 0), "audio": "audio" in types}


DIFF_W, DIFF_H = 96, 54  # frames are compared at this size, so the threshold ignores resolution
PIXEL_DELTA = 30  # a pixel changed when any colour channel moves by more than this (of 255)


def change_score(prev: bytes, cur: bytes) -> float:
    """Percent of pixels whose colour changed noticeably between two RGB24 frames.

    From video-slide-transcript-app: colour, not grayscale, because two slide backgrounds can
    share a gray level. A text-only change on a same-template slide moves ~3-4% of pixels.
    """
    try:
        import numpy as np  # Whisper brings numpy; the pure-Python path is the fallback
    except ImportError:
        np = None
    if np is not None:
        a = np.frombuffer(prev, np.uint8).reshape(-1, 3).astype(np.int16)
        b = np.frombuffer(cur, np.uint8).reshape(-1, 3).astype(np.int16)
        return float((np.abs(a - b).max(axis=1) > PIXEL_DELTA).mean() * 100)
    n = len(cur) // 3
    changed = sum(
        1
        for i in range(0, n * 3, 3)
        if max(abs(prev[i] - cur[i]), abs(prev[i + 1] - cur[i + 1]), abs(prev[i + 2] - cur[i + 2])) > PIXEL_DELTA
    )
    return changed * 100.0 / max(n, 1)


def frames(path: str, every: float = 1.0):
    """Yield (seconds, rgb24 bytes) for one small frame every `every` seconds."""
    exe = _need("ffmpeg")
    size = DIFF_W * DIFF_H * 3
    cmd = [exe, "-v", "error", "-i", path, "-an", "-vf", "fps=1/%s,scale=%d:%d" % (every, DIFF_W, DIFF_H)]
    proc = subprocess.Popen(cmd + ["-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    try:
        i = 0
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield i * every, buf
            i += 1
    finally:
        proc.stdout.close()
        proc.wait()


def scene_changes(path: str, threshold: float = 2.0, every: float = 1.0, _frames=None) -> List[float]:
    """Times (s) where change_score() against the previous sampled frame reaches `threshold` (%)."""
    out, prev = [], None
    for t, buf in _frames if _frames is not None else frames(path, every):
        if prev is not None and change_score(prev, buf) >= threshold:
            out.append(t)
        prev = buf
    return out


def slide_starts(changes: List[float], duration: float, min_gap: float = 4.0) -> List[float]:
    """Slide start times: 0, then each change at least `min_gap` after the previous slide."""
    starts = [0.0]
    for t in sorted(changes):
        if t - starts[-1] >= min_gap and (not duration or duration - t >= 1.0):
            starts.append(round(t, 2))
    return starts


def thumbnail(path: str, at: float, dest: Path, width: int = 480) -> Path:
    exe = _need("ffmpeg")
    dest.parent.mkdir(parents=True, exist_ok=True)
    out = subprocess.run(
        [exe, "-v", "error", "-y", "-ss", "%.2f" % at, "-i", path, "-frames:v", "1"]
        + ["-vf", "scale=%d:-2" % width, "-q:v", "5", str(dest)],
        capture_output=True,
        text=True,
    )
    if out.returncode != 0 or not dest.is_file():
        raise MediaError("could not grab a frame at %.1fs: %s" % (at, out.stderr.strip()[:200]))
    return dest


def per_slide(starts: List[float], segments: List[Segment], duration: float) -> List[Section]:
    """One section per slide; each segment goes to the slide on screen at its midpoint."""
    ends = starts[1:] + [max(duration, segments[-1]["end"] if segments else 0.0)]
    sections = [
        Section(text="", start=s, end=e, title="Slide %d" % (i + 1)) for i, (s, e) in enumerate(zip(starts, ends))
    ]
    for seg in segments:
        mid = (seg["start"] + seg["end"]) / 2
        idx = max(i for i, s in enumerate(starts) if s <= mid) if mid >= starts[0] else 0
        sec = sections[idx]
        sec.text = (sec.text + " " + seg["text"]).strip()
    return sections


# ---------------------------------------------------------------- loaders


def load(path: str, kind: str, **opts) -> Document:
    loader = {"audio": load_audio, "video": load_video, "image": load_image}[kind]
    return loader(path, **opts)


def load_audio(
    path: str, whisper_model: str = "base", window: Optional[float] = None, _transcribe=None, **_
) -> Document:
    segs = (_transcribe or transcribe)(path, whisper_model)
    duration = segs[-1]["end"] if segs else 0.0
    doc = Document(source=path, kind="audio", title=Path(path).stem, sections=windows(segs, window), duration=duration)
    doc.notes.append("transcribed with Whisper %s" % whisper_model)
    return doc


def _slide_ocr(sections: List[Section], ocr: str, doc: Document) -> None:
    be = ocr_mod.backend(ocr)
    if not be:
        if ocr != "none":
            doc.notes.append("no OCR backend: slide text not read (make setup-ocr)")
        return
    name, fn = be
    for sec in sections:
        if sec.image:
            text = fn(sec.image).strip()
            if text:
                first = text.splitlines()[0].strip()
                sec.title = "%s: %s" % (sec.title, first[:70])
                sec.text = ("[slide] %s\n\n%s" % (" / ".join(text.splitlines()), sec.text)).strip()
    doc.notes.append("slide text read with %s OCR" % name)


def load_video(
    path: str,
    whisper_model: str = "base",
    window: Optional[float] = None,
    scene: float = 2.0,
    min_slide: float = 4.0,
    ocr: str = "auto",
    work_dir: Optional[Path] = None,
    _transcribe=None,
    **_,
) -> Document:
    info = probe(path)
    segs = (_transcribe or transcribe)(path, whisper_model) if info["audio"] else []
    duration = info["duration"] or (segs[-1]["end"] if segs else 0.0)
    starts = slide_starts(scene_changes(path, scene), duration, min_slide)
    doc = Document(source=path, kind="video", title=Path(path).stem, duration=duration)
    window = window or auto_window(duration)
    if len(starts) == 1 and duration > window:
        doc.sections = windows(segs, window)  # no slides: a talking head, say
        doc.notes.append("no slide changes found; outline uses %ds windows" % window)
    else:
        doc.sections = per_slide(starts, segs, duration)
        work = Path(work_dir or data_dir() / "frames" / _sha(path))
        for i, sec in enumerate(doc.sections):
            at = min(sec.start + 0.5, max(0.0, duration - 0.1))
            sec.image = str(thumbnail(path, at, work / ("slide-%03d.jpg" % (i + 1))))
        _slide_ocr(doc.sections, ocr, doc)
        doc.notes.append("%d slides detected (>= %s%% of pixels changed)" % (len(starts), scene))
    if info["audio"]:
        doc.notes.append("transcribed with Whisper %s" % whisper_model)
    else:
        doc.notes.append("no audio track")
    return doc


def load_image(path: str, ocr: str = "auto", **_) -> Document:
    be = ocr_mod.backend(ocr)
    if not be:
        raise MediaError("images need OCR: run `make setup-ocr` (macOS Vision) or install tesseract")
    name, fn = be
    from .extract import pack, paragraphs

    text = fn(path)
    doc = Document(source=path, kind="image", title=Path(path).stem, sections=pack(paragraphs(text)) or [Section("")])
    doc.notes.append("text read with %s OCR" % name)
    return doc
