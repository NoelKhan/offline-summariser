# offline-summariser

Summarise recordings, videos, PDFs, web pages, text and images **without anything leaving
your machine**. Point it at a file and you get:

- the **transcript** or extracted text
- a **summary**, **key points** and **action items**
- a **timestamped outline**: time windows for audio, one entry per slide for video, pages for PDFs, headings for documents

as **Markdown**, **JSON** and **one self-contained HTML report** (slide frames inlined, dark mode, no external requests).

Speech goes through [Whisper](https://github.com/openai/whisper); the writing is done by a
local model through [Ollama](https://ollama.com) (`mistral:7b-instruct` by default). Long
inputs are handled with **map-reduce**: each chunk is summarised, then the notes are merged in
rounds. With no model running, a built-in **extractive engine** still produces a usable draft.

```text
$ bin/summarise samples/team-sync-talk.m4a
  reading samples/team-sync-talk.m4a
  audio: 3 sections, 262 words
  map 1/1 (0:00-1:29, 1476 chars)
  outline: 3 sections
samples/team-sync-talk.m4a -> summaries/team-sync-talk.md, summaries/team-sync-talk.json, summaries/team-sync-talk.html
```

## Quick start

You need Python 3.9+ and ffmpeg (`brew install ffmpeg`). Ollama is optional but recommended.

```bash
make setup-whisper                  # .venv + openai-whisper (on Apple silicon it uses /usr/bin/python3, which installs torch)
ollama pull mistral:7b-instruct     # optional: model-written summaries
make setup-ocr                      # optional, macOS: Apple Vision OCR for images, slide text and scanned PDFs (~4 MB)
make doctor                         # what's available
make demo                           # every bundled sample -> .data/demo/*.html
```

Then on your own files:

```bash
bin/summarise lecture.mp4 notes.pdf https-saved-page.html -o summaries/
bin/summarise meeting.m4a --whisper-model small          # better transcripts, slower
bin/summarise long-report.pdf --model qwen2.5:7b-instruct  # any Ollama model
bin/summarise draft.md --engine extractive               # no model at all
```

| Input | Extensions                              | How it is read                                                                                                                                                                     |
| ----- | --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audio | .m4a .mp3 .wav .flac .ogg .opus .aiff … | Whisper, segments grouped into ~8 outline windows                                                                                                                                  |
| Video | .mp4 .mov .mkv .webm …                  | Whisper for speech, frame differences for slide changes, a thumbnail and (with OCR) the slide text per slide                                                                       |
| PDF   | .pdf                                    | `pdftotext` if installed, else pypdf, else a small built-in reader; one section per page. Pages with no text layer (scans) are rendered and OCR'd when an OCR backend is installed |
| HTML  | .html .htm                              | standard-library parser; keeps the article, drops scripts, menus, asides and footers; sections at h1-h3                                                                            |
| Text  | .txt .md .rst .srt .vtt …               | Markdown headings become sections; subtitle cues are stripped                                                                                                                      |
| Image | .png .jpg .heic …                       | OCR (Apple Vision or tesseract), when installed                                                                                                                                    |

Useful options: `--chunk-chars` (map step size, default 6000), `--window` (seconds per audio
outline entry), `--scene` and `--min-slide` (slide detection), `--ocr none|vision|tesseract`,
`--no-cache`. `bin/summarise --help` lists them all.

## Examples

Every file in [`examples/`](examples/) was generated from the synthetic inputs in
[`samples/`](samples/) by `make examples` (real Whisper base and `mistral:7b-instruct`):

| Example                                                         | Input                              | Shows                                                                     |
| --------------------------------------------------------------- | ---------------------------------- | ------------------------------------------------------------------------- |
| [meeting-audio](examples/meeting-audio/team-sync-talk.md)       | 90 s `say`-voiced team meeting     | transcript, action items with owners, timestamped outline                 |
| [slide-video](examples/slide-video/how-it-works.md)             | 48 s, five slides plus narration   | slide detection, OCR'd slide titles, speech per slide, frames in the HTML |
| [handbook-pdf](examples/handbook-pdf/garden-handbook.md)        | three-page handbook PDF            | page outline with model headings                                          |
| [scanned-pdf](examples/scanned-pdf/garden-handbook-scan.md)     | the same handbook as page images   | every page read with Apple Vision OCR, then summarised                    |
| [map-reduce-pdf](examples/map-reduce-pdf/garden-handbook.md)    | the same PDF, `--chunk-chars 1200` | three map steps, then one reduce                                          |
| [web-page](examples/web-page/rainwater-tank-guide.md)           | blog-style HTML page               | boilerplate stripped, headings as outline                                 |
| [extractive-audio](examples/extractive-audio/team-sync-talk.md) | the meeting, `--engine extractive` | what you get with no model                                                |

From the meeting example (Whisper base, mistral:7b-instruct):

```markdown
# Weekly Sync Recap for Lantern Notes App

_audio · 1:29 · 262 words · engine ollama:mistral:7b-instruct · 1 chunk(s)_

## Action items

- [ ] Priya investigates sync screen crash by Thursday
- [ ] Marco profiles notebook loader and shares results
- [ ] updates help pages after menu change
- [ ] Everyone sends designer referrals to Dana by the end of the month

## Outline

- **0:00** Weekly Sync: Lantern Notes App Release & Issues
- **0:31** Onboarding Survey Results & Changes
- **1:04** Reminders: Office Closure, Hiring, and Next Sync
```

The third action item lost its owner ("Sam"): Whisper base heard the name differently. That
is typical of the limits below, and why the transcript ships with every report.

## How it works

```text
file ──extract──▶ Document (sections: pages / headings / time windows / slides)
                    │
                    ├─ chunk: pack sections into ≤ --chunk-chars pieces (split long ones at sentences)
                    ├─ map: each chunk ──engine──▶ {headline, summary, key_points, action_items}
                    ├─ reduce: merge notes in rounds until one is left (skipped for one chunk)
                    └─ outline: sections without a real heading get one (batched, ≤ 8 per call)
                                         │
                                         ▼
                        report: <name>.md, <name>.json, <name>.html (+ <name>-slides/*.jpg)
```

| Module          | Job                                                                                                                                |
| --------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| `extract.py`    | file type detection; text, Markdown, subtitles, HTML and PDF into sections                                                         |
| `media.py`      | Whisper transcription (cached per file and model), audio windows, slide detection and frames                                       |
| `pdf.py`        | PDF text (pdftotext → pypdf → built-in), page rendering for OCR (pdftoppm → Quartz), and the tiny PDF writers used for the samples |
| `ocr.py`        | optional Apple Vision / tesseract OCR                                                                                              |
| `chunk.py`      | chunking and batching                                                                                                              |
| `summarise.py`  | the map-reduce pipeline and outline                                                                                                |
| `llm.py`        | Ollama prompts, JSON parsing, on-disk reply cache, per-step fallback                                                               |
| `extractive.py` | the no-model engine                                                                                                                |
| `report.py`     | Markdown, JSON and HTML output                                                                                                     |
| `cli.py`        | `bin/summarise`                                                                                                                    |

Design choices:

- **Standard library only** in the core. Whisper, pypdf and pyobjc are optional extras, and each is imported only when needed.
- **Everything stays in the project folder**: Whisper weights in `.data/models`, transcripts and model replies cached in `.data/cache` (so reruns are instant and repeatable), slide frames in `.data/frames`.
- **JSON replies**: Ollama runs in JSON mode at temperature 0.2 with a fixed seed. A reply that can't be used falls back to the extractive engine for that one step, and the report's notes say so.
- **Slide detection** compares 96×54 frames by colour (the approach of an earlier video-slide-transcript project) rather than ffmpeg's scene score, which misses slide changes between backgrounds of similar brightness. Each transcript segment goes to the slide on screen at its midpoint.

## Limits

- Summaries come from a 7B model: good at structure and action items, but they can drop or blur details. Check important facts against the transcript.
- Whisper mishears names and jargon, especially the `tiny` and `base` models. Use `--whisper-model small` or larger when names matter.
- Scanned PDFs need an OCR backend and a page renderer (`pdftoppm` from poppler, or Quartz after `make setup-ocr`). OCR reads plain text only: no columns, tables, handwriting or skew correction.
- No speaker labels: meetings come out as one stream of text.
- Slide detection is tuned for slides; busy footage with lots of motion gives many false slides (raise `--scene`, or `--min-slide`).
- Whisper runs on the CPU here (`fp16=False`), so long recordings take a while: try `--whisper-model tiny` for a quick first pass. Transcripts are cached, so only the first run pays.

## Development

```bash
ci/run.sh --fast      # preflight, static (compileall, pyflakes, shellcheck), unit tests
ci/run.sh             # + e2e (ffmpeg + Whisper tiny on the samples) + live (Ollama on the PDF and HTML samples)
make samples          # rebuild samples/ (macOS: say, ffmpeg, AppKit; poppler for the scan)
make examples         # rebuild examples/ (needs Ollama)
```

Stages print `SKIP:` and pass when their tool is missing, so the fast path works anywhere.
Each run writes `.data/ci/<run>/report.md` and `report.json`.

To grow the project with Claude (or any coding assistant), start from
[`docs/prompts/`](docs/prompts/): one ready-to-paste brief per roadmap item.

## Contributing

Issues and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup,
checks and how changes land, and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE) © 2026 Noel Khan. The samples are synthetic and were made for this project
(text written for it, voices from macOS `say`), so they are covered by the same license.
