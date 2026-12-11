# Prompts for growing offline-summariser with Claude

Each `NN-<feature>.md` file is a self-contained brief for one roadmap item. Paste the whole
file into a new Claude Code session (or another coding assistant) opened at the repository
root. The brief says which files to read first, what to build, the constraints, and the exact
commands that must pass, so the session can work without this conversation's history.

## How to use one

1. Pick an item from [ROADMAP.md](../../ROADMAP.md) under **Next**; its brief has the same number.
2. Start a fresh session in the repo, on a new branch.
3. Paste the brief. Let it read the "Context" files before it writes code.
4. Check the "Acceptance criteria" yourself: run the commands, open the generated report.
5. Move the item to **Now** in ROADMAP.md in the same pull request.

## Writing a new one

Copy [`_template.md`](_template.md). Keep it to one pull request's worth of work. Be specific
about file names, function signatures and test names; a vague brief gets a vague change.
Acceptance criteria should be commands with expected results, not opinions.

## Ground rules every brief repeats

- Offline only: no network calls except the local Ollama server and the one-time Whisper download.
- Core stays standard-library; new dependencies are optional extras, imported lazily, and a missing one gives a clear message, never a crash.
- TDD: write the failing test first, using `tests/fakes.py` instead of real models.
- `ci/run.sh --fast` must pass; `ci/run.sh` too when the change touches media or prompts.
- Samples stay synthetic.
