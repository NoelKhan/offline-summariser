# Contributing to offline-summariser

Thanks for your interest! offline-summariser turns audio, video, PDF, HTML, text and images into
summaries, key points, action items and an outline, all on your own machine (Whisper + a local
model through Ollama). Issues, ideas and pull requests are all welcome, from first-time
contributors too.

## Getting started

You need Python 3.9+ and ffmpeg. Optional: Ollama (model-written summaries), poppler
(`pdftotext`, better PDF text), and on macOS the Vision OCR extra.

```bash
make setup-whisper          # .venv from /usr/bin/python3 plus openai-whisper (macOS: arm64 Python)
make setup-ocr              # optional: Apple Vision OCR for images and slide text (~4 MB)
make demo                   # every bundled sample -> .data/demo/*.html
```

## Checks

CI runs locally, so you get the same results on your machine as the maintainer:

```bash
ci/run.sh --fast            # quick: static checks and unit tests (no Whisper, no network)
ci/run.sh                   # + e2e (ffmpeg + Whisper on the samples) + live (needs Ollama)
```

Please run the quick checks before opening a pull request, and add or update
tests for any behaviour you change. The engines are swappable, so most logic can be
tested with the fakes in `tests/fakes.py` and no model at all.

## Good places to start

The [ROADMAP](ROADMAP.md) lists small, PR-sized items, and [docs/prompts/](docs/prompts/)
has a ready-made brief for each "next" item. A few favourites:

- OCR for scanned PDFs (pages with no text layer)
- `.docx` and `.epub` input
- a small local web UI that wraps `bin/summarise`
- speaker labels for meetings

Issues labelled `good first issue` or `help wanted` are a good way in. If you
plan something bigger, open an issue first so we can agree on the approach.

## Pull requests

- Keep each pull request to one change, with a short description of what and why.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/),
  e.g. `feat: add docx input` or `fix: handle empty transcripts`.
- Keep it offline: no network calls except to the local Ollama server and the one-time
  Whisper weight download. Never commit private recordings or documents; samples are
  synthetic (`scripts/make-samples.py`).

How changes land: this repository is published from the maintainer's main
workspace. Accepted pull requests are applied there with your authorship kept,
then synced back here, so your PR may be closed as "merged upstream" instead of
merged with the button. Your commits and credit stay intact.

## Code of conduct

Be kind and constructive. See [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
