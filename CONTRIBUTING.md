# Contributing to soundslikeme

Thanks for helping. soundslikeme is small on purpose, so changes that keep it small and private are the easiest to merge.

## Setup

1. Clone the repo.
2. Use Python 3.9 or newer. There are no packages to install.
3. Run the tests from the repo root:

        python3 -W error -m unittest discover -s tests -t .

The suite must pass with no warnings before you open a pull request.

## Project layout

- `skills/soundslikeme/SKILL.md`: the instructions the agent follows.
- `skills/soundslikeme/scripts/sl.py`: the command-line entry point.
- `skills/soundslikeme/scripts/soundslikeme/`: the package. `sources/` reads chat logs, `importers/` reads posts, `share/` builds the card and quiz.
- `skills/soundslikeme/modes/`: platform notes for writing posts.
- `tests/`: the unittest suite. Fixtures live in `tests/fixtures/`.
- `evals/`: the development eval harness. It is not shipped with the CLI.

## Rules

- Standard library only. No new dependencies.
- Python 3.9 or newer. Do not use `match` statements or other newer syntax.
- Synthetic fixtures only. Never commit real chat logs, personal posts or anything from `evals/private/`.
- Every user error exits with code 1 and a clear message, with no traceback. The one exception is exit code 2, used when soundslikeme is not set up yet (run `setup` first).
- Nothing leaves the user's machine. Any change that sends text anywhere needs a clear reason and a discussion first.

## Proposing a change

Open an issue first for anything larger than a bug fix, so we can agree on the approach. Keep each pull request to one change, add or update tests with it, and fill in the pull request template. Use a short, descriptive title.

For security problems, do not open a public issue. See [SECURITY.md](SECURITY.md).
