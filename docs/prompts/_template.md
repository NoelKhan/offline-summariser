# NN: <feature name>

## Context

Read these first:

- `README.md` (How it works) and `ROADMAP.md`
- `src/offline_summariser/<module>.py`: <why>
- `tests/test_<module>.py`: <the style to follow>

<Two or three sentences on the current behaviour and why it falls short.>

## Goal

<What the user can do afterwards, in one paragraph. Include the exact CLI or function signature.>

## Constraints

- Offline only; core stays standard-library; new dependencies are optional and lazily imported.
- Write the failing tests first; use `tests/fakes.py` instead of real models.
- Keep functions small (flake8 max complexity 12); black, line length 120.
- <feature-specific constraints>

## Acceptance criteria

- [ ] `ci/run.sh --fast` passes, with new tests: <test names>
- [ ] `<command>` produces <expected result>
- [ ] README (inputs table or options) and ROADMAP updated

## Out of scope

- <things a reasonable person might add but shouldn't, in this PR>

## Done means

<One sentence: the observable result, merged, with the roadmap item moved to Now.>
