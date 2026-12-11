"""summarise: offline summaries of audio, video, PDF, HTML, text and image files."""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__, ocr, pdf
from .chunk import DEFAULT_CHARS
from .extract import KINDS, UnsupportedInput, load
from .extractive import Extractive
from .llm import DEFAULT_MODEL, Ollama
from .media import MediaError
from .ollama import DEFAULT_URL, Client, OllamaError
from .report import write
from .summarise import EmptyInput, summarise


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="summarise",
        description="Summarise files fully offline: transcript or text, summary, key points, "
        "action items and an outline, as Markdown, JSON and one HTML report.",
    )
    p.add_argument("files", nargs="*", help="inputs: " + " ".join(sorted(KINDS)))
    p.add_argument("-o", "--out", default="summaries", help="output folder (default: summaries)")
    p.add_argument(
        "--engine",
        choices=["auto", "ollama", "extractive"],
        default="auto",
        help="auto uses Ollama when it is running, else the extractive engine",
    )
    p.add_argument("--model", default=DEFAULT_MODEL, help="Ollama model (default: %(default)s)")
    p.add_argument("--ollama-url", default=DEFAULT_URL)
    p.add_argument("--whisper-model", default="base", help="tiny, base, small... (default: base)")
    p.add_argument("--chunk-chars", type=int, default=DEFAULT_CHARS, help="characters per map step")
    p.add_argument(
        "--window", type=float, default=None, help="audio: seconds per outline entry (default: about 8 entries)"
    )
    p.add_argument("--scene", type=float, default=2.0, help="video: percent of pixels that must change for a new slide")
    p.add_argument("--min-slide", type=float, default=4.0, help="shortest slide, in seconds")
    p.add_argument(
        "--ocr",
        choices=["auto", "vision", "tesseract", "none"],
        default="auto",
        help="OCR for images, slide text and scanned PDF pages",
    )
    p.add_argument("--no-cache", action="store_true", help="ask the model again even for cached prompts")
    p.add_argument("-q", "--quiet", action="store_true")
    p.add_argument("--doctor", action="store_true", help="show which tools and models are available")
    p.add_argument("--version", action="version", version="offline-summariser " + __version__)
    return p


def doctor(client: Client, model: str) -> int:
    def row(name, ok, detail):
        print("%-10s %-4s %s" % (name, "ok" if ok else "--", detail))

    has_whisper = importlib.util.find_spec("whisper") is not None
    up = client.available()
    tags = client.tags() if up else []
    be = ocr.backend()
    row("ffmpeg", bool(shutil.which("ffmpeg")), "audio and video")
    row("whisper", has_whisper, "openai-whisper (make setup-whisper)")
    row("ollama", up, client.base_url)
    row("model", model in tags or model + ":latest" in tags, model)
    row("pdftotext", bool(shutil.which("pdftotext")), "better PDF text; a built-in reader is the fallback")
    row("ocr", be is not None, be[0] if be else "images, slide text, scanned PDFs (make setup-ocr)")
    renderer = pdf.rasteriser()
    row(
        "pdf pages", renderer is not None, renderer or "renders scanned PDF pages: pdftoppm (poppler) or make setup-ocr"
    )
    return 0


def pick_engine(args, client: Client, say):
    if args.engine == "extractive":
        return Extractive()
    if args.engine == "auto" and not client.available():
        say("Ollama is not running at %s: using the extractive engine" % client.base_url)
        return Extractive()
    return Ollama(args.model, client, cache=not args.no_cache)


def run_one(path: str, args, engine, say) -> dict:
    opts = dict(
        whisper_model=args.whisper_model, window=args.window, scene=args.scene, min_slide=args.min_slide, ocr=args.ocr
    )
    say("reading %s" % path)
    doc = load(path, **opts)
    say("%s: %d sections, %d words" % (doc.kind, len(doc.sections), len(doc.text.split())))
    result = summarise(doc, engine, args.chunk_chars, say)
    paths = write(result, Path(args.out), Path(path).stem)
    print("%s -> %s" % (path, ", ".join(str(p) for p in paths.values())))
    return result


def main(argv: Optional[List[str]] = None) -> int:
    args = parser().parse_args(argv)

    def say(msg):
        if not args.quiet:
            print("  " + msg, file=sys.stderr)

    try:
        client = Client(args.ollama_url)
    except OllamaError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if args.doctor:
        return doctor(client, args.model)
    if not args.files:
        parser().print_usage(sys.stderr)
        return 2
    engine = pick_engine(args, client, say)
    failed = 0
    for f in args.files:
        try:
            run_one(f, args, engine, say)
        except (UnsupportedInput, MediaError, EmptyInput, OllamaError, FileNotFoundError, OSError) as e:
            print("error: %s: %s" % (f, e), file=sys.stderr)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
