# 03: Folder and batch mode with an index page

## Context

Read these first:

- `src/offline_summariser/cli.py`: `main()` loops over files and keeps going after a failure
- `src/offline_summariser/report.py`: `write()`, `to_html()` and its `CSS`
- `tests/test_cli.py`

## Goal

`bin/summarise <folder> -o out/` summarises every supported file under the folder (recursive,
sorted), mirrors the folder structure under `out/`, skips a file when its `.json` report is
newer than the input (`--force` to redo), and writes `out/index.html` and `out/index.md`:
one row per report with title, kind, duration or word count, first sentence of the summary,
number of action items, and a relative link. Failures are listed in the index too.

## Constraints

- Skip hidden files/folders and the output folder itself if it is inside the input.
- The index reuses `report.CSS` and stays self-contained.
- Exit code 1 if any file failed, 0 otherwise (as today).

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_folder_mode_mirrors_structure`, `test_up_to_date_reports_are_skipped`, `test_index_lists_reports_and_failures`
- [ ] `bin/summarise samples -o .data/batch --engine extractive` writes `.data/batch/index.html` with 5 rows (the four samples and `samples/README.md`); running it again prints "skipped 5 (up to date)"
- [ ] README and ROADMAP updated

## Out of scope

- Parallel processing, watching folders for changes, a cross-document summary.

## Done means

One command summarises a folder and leaves a browsable index, merged with tests.
