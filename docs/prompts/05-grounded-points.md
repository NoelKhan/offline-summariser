# 05: Quote-grounded key points and action items

## Context

Read these first:

- `src/offline_summariser/summarise.py` (result shape), `chunk.py` (`sentences`), `extractive.py` (`words`)
- `src/offline_summariser/report.py`: how key points and action items render
- `examples/meeting-audio/team-sync-talk.json`: a real result

Model-written points are paraphrases with no link back to the source, so a reader can't check them.

## Goal

After the reduce step, match each key point and action item to its best supporting source
sentence(s) by word overlap (stop words removed; score = shared content words / point's
content words). Store `{"text": ..., "source": {"start"|"page"|"section": ..., "quote": ..., "score": ...}}`
in new fields `key_points_grounded` / `action_items_grounded` (keep the plain lists for
compatibility). Reports show the timestamp or page next to each point (linking to the
transcript anchor in HTML) and mark points with score < 0.3 as "not found in source".

## Constraints

- Pure Python, no embeddings. Deterministic.
- Sentences keep their section's start time / page, so build an index once per document.
- Add HTML anchors (`id="t-0-31"`, `id="p-3"`) to transcript sections.

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes with `test_points_link_to_best_sentence`, `test_unmatched_point_is_flagged`, `test_markdown_shows_timestamps_on_points`
- [ ] `make examples` regenerates examples whose action items show times (e.g. "0:2x" for the Priya item)
- [ ] README "How it works" mentions grounding; ROADMAP updated

## Out of scope

- Asking the model for citations, embeddings, fixing the model's wording.

## Done means

Every point in a report can be checked against the source in one click, merged with tests.
