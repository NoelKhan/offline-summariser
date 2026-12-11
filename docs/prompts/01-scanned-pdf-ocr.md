# 01: OCR for scanned PDFs

## Context

Read these first:

- `src/offline_summariser/extract.py`: `load_pdf()` and the note it adds when a PDF has no text
- `src/offline_summariser/pdf.py`: `read_pages()` and its reader fallbacks
- `src/offline_summariser/ocr.py`: `backend()` returns `(name, fn)` or None
- `tests/test_extract.py`, `tests/test_media.py` (`test_images_with_ocr_become_text` shows how OCR is faked)

Today a scanned PDF (pages are images, no text layer) gives "no text found" and the note
"no text layer found: a scanned PDF needs OCR".

## Goal

Pages whose extracted text is empty (or under 20 characters) are rasterised and OCR'd, so a
scanned PDF summarises like any other. Add `rasterise(path, page, dest) -> Path` to `pdf.py`
using `pdftoppm -r 150 -png -f N -l N` when it is on PATH, and use it from `load_pdf()` when
`ocr.backend(opts["ocr"])` is available. Mixed PDFs keep their text pages as they are.
`load()` must pass the `ocr` option through to `load_pdf`.

## Constraints

- Offline; no new required dependency. No pdftoppm or no OCR backend: keep today's behaviour and note which is missing.
- OCR'd pages get the note "page N read with <backend> OCR" (one summary note, not one per page, when many).
- Tests fake both `pdftoppm` (monkeypatch the rasterise function) and OCR; no real OCR in unit tests.
- Add a synthetic scanned sample only if it's tiny (< 200 KB): e.g. render a page of `samples/garden-handbook.pdf` to PNG and wrap it into a PDF with `img2pdf`-free code, or skip the sample and test with fakes.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with new tests `test_scanned_pages_are_ocred`, `test_text_pages_are_not_ocred`, `test_no_ocr_backend_keeps_the_note`
- [ ] On macOS with `make setup-ocr` and poppler: `bin/summarise <a scanned pdf> --engine extractive` produces a non-empty summary
- [ ] README inputs table and Limits section updated; ROADMAP item 1 moved to Now

## Out of scope

- Layout analysis (columns, tables), handwriting, rotating skewed scans.

## Done means

A scanned PDF yields a report with OCR'd text and a note saying so, merged with tests.
