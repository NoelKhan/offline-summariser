# Roadmap

Each item is meant to be one pull request. Items under **Next** have a ready-to-paste brief in
[docs/prompts/](docs/prompts/) (the number matches the file).

## Now (done)

- CLI for audio, video, PDF, HTML, text and images (OCR optional)
- Whisper transcription with on-disk cache; Ollama engine in JSON mode with reply cache and per-step fallback
- Map-reduce for long inputs; outline headings batched per call
- Slide detection by frame colour difference, a frame and (with OCR) slide text per slide
- Markdown, JSON and self-contained HTML reports
- Extractive no-model engine; bundled synthetic samples and generated examples
- Local-first CI: preflight, static, unit, e2e (Whisper), live (Ollama)
- OCR for scanned PDFs: pages with no text layer are rendered (`pdftoppm`, or Quartz on macOS) and read with the OCR backend; mixed PDFs keep their text pages

## Next

2. **`.docx` and `.epub` input**: both are zip files of XML/HTML, readable with the standard library. → `02-docx-epub-input.md`
3. **Folder and batch mode**: `bin/summarise <dir>` walks a folder, skips files whose report is newer, and writes an `index.html` linking every report. → `03-folder-batch-index.md`
4. **Local web UI**: `bin/summarise --serve` with a stdlib `http.server` page to drop a file and watch progress; localhost only. → `04-local-web-ui.md`
5. **Quote-grounded key points**: link each key point and action item to the transcript time or page it came from, and flag points with no match. → `05-grounded-points.md`
6. **Speaker labels for meetings**: optional diarisation (e.g. pyannote when installed) that tags transcript segments and adds owners to action items. → `06-speaker-labels.md`
7. **Prompt presets**: `--style meeting|lecture|article|brief` with tuned prompts and outline windows, kept in one file. → `07-prompt-presets.md`

## Later

- Subtitle export (`.srt`/`.vtt`) from the Whisper segments
- Streaming progress for long jobs (`--json-progress` lines) and resume after a crash
- Faster transcription backends (whisper.cpp / MLX) behind the same `transcribe()` signature
- Translation: summarise non-English input into English (Whisper `task=translate`)
- An evaluation set: synthetic inputs with expected action items, scored per model
- Package on PyPI as `offline-summariser` with the `whisper` and `ocr` extras
