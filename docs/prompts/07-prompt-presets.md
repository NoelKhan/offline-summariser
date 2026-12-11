# 07: Prompt presets

## Context

Read these first:

- `src/offline_summariser/llm.py`: `MAP_PROMPT`, `REDUCE_PROMPT`, `HEADINGS_PROMPT`
- `src/offline_summariser/summarise.py`: `KIND_WORD` and the `ctx` passed to the engine
- `tests/test_llm.py`

One prompt set serves meetings, lectures and articles alike, so lectures get "action items"
they don't have and meetings get generic key points.

## Goal

`--style auto|meeting|lecture|article|brief`. Presets live in one new module `presets.py` as
data: per style, extra instructions for map and reduce, the number of key points, whether
action items are requested (lectures: "questions to review" instead, stored in the same
field but labelled by the report), and a default outline window. `auto` picks meeting for
audio, lecture for video with slides, article for html/pdf/text. The chosen style goes into
the JSON result and the report header.

## Constraints

- Prompts stay JSON-mode with the same reply shape, so `clean_partial` and the cache keep working.
- The extractive engine ignores styles except the action-items label.
- No prompt text duplicated between presets: compose from shared parts.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_auto_style_by_kind`, `test_lecture_style_relabels_action_items`, `test_style_changes_the_prompt_and_cache_key`
- [ ] `ci/run.sh` live stage still passes
- [ ] `make examples` output for the slide video shows "Questions to review"; README options and ROADMAP updated

## Out of scope

- User-defined preset files, per-model prompt tuning, translation.

## Done means

Each input kind gets a fitting summary shape by default, merged with tests and examples.
