#!/usr/bin/env bash
# Rebuild examples/ from samples/ with real Whisper and Ollama (mistral:7b-instruct by default).
# Model replies are cached in .data/cache, so a rerun with the same inputs repeats the same output.
set -euo pipefail
cd "$(dirname "$0")/.."
MODEL="${OSUM_MODEL:-mistral:7b-instruct}"
run() { local name=$1; shift; rm -rf "examples/$name"; bin/summarise -q -o "examples/$name" "$@"; }
run meeting-audio --engine ollama --model "$MODEL" samples/team-sync-talk.m4a
run slide-video --engine ollama --model "$MODEL" samples/how-it-works.mp4
run handbook-pdf --engine ollama --model "$MODEL" samples/garden-handbook.pdf
run web-page --engine ollama --model "$MODEL" samples/rainwater-tank-guide.html
# The same handbook as a scan with no text layer: every page goes through OCR.
run scanned-pdf --engine ollama --model "$MODEL" samples/garden-handbook-scan.pdf
# The same PDF in small chunks, to show map-reduce: several map steps, then a reduce.
run map-reduce-pdf --engine ollama --model "$MODEL" --chunk-chars 1200 samples/garden-handbook.pdf
# No model at all: what you get when Ollama is not running.
run extractive-audio --engine extractive samples/team-sync-talk.m4a
