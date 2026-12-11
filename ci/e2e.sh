#!/usr/bin/env bash
# e2e stage: the bundled talk and slide video through real ffmpeg and Whisper (tiny), extractive engine.
# Skips (exit 0, "SKIP:" line) when a tool is missing.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
PY="${1:-.venv/bin/python}"
command -v ffmpeg >/dev/null || { echo "SKIP: ffmpeg not installed"; exit 0; }
"$PY" -c 'import whisper' 2>/dev/null || { echo "SKIP: openai-whisper not installed (make setup-whisper)"; exit 0; }
# Whisper weights are shared across runs in .data/models, not the per-run data dir.
mkdir -p .data/models "$OSUM_DATA_DIR"
ln -sfn "$PWD/.data/models" "$OSUM_DATA_DIR/models"
OSUM_E2E=1 "$PY" -m pytest -q -p no:cacheprovider tests/test_e2e.py
