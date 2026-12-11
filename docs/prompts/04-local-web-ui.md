# 04: Local web UI

## Context

Read these first:

- `src/offline_summariser/cli.py` (`run_one`, `pick_engine`) and `report.py` (`to_html`)
- `tests/test_cli.py`

The old project had a React/Express scaffold that never worked; it was removed. The rule for a
UI here: small, standard library, and tested, or not at all.

## Goal

`bin/summarise --serve [--port 8765]` starts a `http.server`-based app on 127.0.0.1 only:

- `GET /`: one page (inline CSS/JS, no CDN) with a file picker / drop zone, engine and model fields, and a list of past jobs.
- `POST /jobs` (multipart or raw body with `X-Filename`): saves the upload under `.data/uploads/<id>/`, runs the pipeline in a worker thread, returns `{"id": ...}`.
- `GET /jobs/<id>`: `{"state": "queued|running|done|failed", "log": [...], "report": "/jobs/<id>/report.html"}`; the page polls it every second.
- `GET /jobs/<id>/report.html|.md|.json`: the outputs.

## Constraints

- Bind to 127.0.0.1 only; refuse other `Host` headers; cap uploads at 2 GB; sanitise filenames; one job at a time (a queue).
- No new dependencies. Keep the server in its own module `web.py` under ~250 lines.
- Tests start the server on port 0 in a thread and use `urllib` with the extractive engine.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_upload_runs_a_job`, `test_job_status_reports_failure`, `test_rejects_foreign_host_header`, `test_filename_is_sanitised`
- [ ] Manually: `bin/summarise --serve`, drop `samples/garden-handbook.pdf`, see the report in the page
- [ ] README gets a "Web UI" section; ROADMAP updated

## Out of scope

- Authentication, multiple users, remote access, a JS framework or build step.

## Done means

A tested, localhost-only page that turns a dropped file into a report, merged.
