# 06: Speaker labels for meetings

## Context

Read these first:

- `src/offline_summariser/media.py`: `transcribe()` (segments, cache), `windows()`, `load_audio()`
- `src/offline_summariser/llm.py`: `MAP_PROMPT`
- `tests/test_media.py`: `FakeModel` and the cache test

Meetings come out as one stream of text, so action items often lose their owner.

## Goal

`--speakers` turns on optional diarisation: a `diarise(path) -> [(start, end, "SPEAKER_00"), ...]`
function behind a backend check like `ocr.backend()`, first backend `pyannote.audio` when it
is installed and its model is already downloaded locally. Each Whisper segment gets the
speaker with the largest overlap; section text becomes `SPEAKER_00: ...` lines; the map prompt
mentions that lines are speaker-labelled. `--speaker-names "Priya,Marco"` maps labels in order of first appearance.

## Constraints

- Optional and lazily imported; without a backend, `--speakers` prints a clear message and continues unlabelled.
- Never download models implicitly; document the one-time setup in README.
- Cache diarisation per file like transcripts.
- Unit tests use a fake diariser.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_segments_get_overlapping_speaker`, `test_speaker_names_map_in_order`, `test_missing_backend_is_reported`
- [ ] Without pyannote: `bin/summarise samples/team-sync-talk.m4a --speakers --engine extractive` succeeds and notes "no diarisation backend"
- [ ] README and ROADMAP updated

## Out of scope

- Training or fine-tuning, voice identification across files, video face tracking.

## Done means

Meeting transcripts can be speaker-labelled when a local diariser is present, merged with tests.
