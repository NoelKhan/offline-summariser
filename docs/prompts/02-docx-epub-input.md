# 02: `.docx` and `.epub` input

## Context

Read these first:

- `src/offline_summariser/extract.py`: `KINDS`, `load()`, `html_sections()` and `split_headings()`
- `tests/test_extract.py`: how small inputs are built in `tmp_path`

Both formats are zip files: `.docx` keeps the body in `word/document.xml`; `.epub` lists XHTML
chapters in its OPF spine.

## Goal

`bin/summarise report.docx` and `bin/summarise book.epub` work. Add kinds `docx` and `epub`.

- docx: read `word/document.xml` with `zipfile` + `xml.etree`; paragraphs from `w:p`/`w:t`; paragraphs whose style (`w:pStyle`) is `Heading1`-`Heading3` or `Title` start sections. Title from `docProps/core.xml` `dc:title`, else the first heading.
- epub: find the OPF via `META-INF/container.xml`, follow the spine order, run each chapter through `html_sections()`, title from `dc:title`.

## Constraints

- Standard library only. Reject zip entries with absolute paths or `..` (zip-slip) and cap total uncompressed size read at 50 MB.
- Tests build tiny `.docx`/`.epub` files in `tmp_path` with `zipfile`; no binary fixtures.
- `KIND_WORD` in `summarise.py` gets "Word document" and "e-book".

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_docx_headings_become_sections`, `test_epub_follows_spine_order`, `test_oversized_or_unsafe_zip_is_rejected`
- [ ] `bin/summarise <tmp>.docx --engine extractive` writes all three reports
- [ ] README inputs table and ROADMAP updated

## Out of scope

- `.doc`, `.odt`, `.pptx`, tables and images inside the documents, footnotes.

## Done means

Word and EPUB files summarise with a heading-based outline, merged with tests.
