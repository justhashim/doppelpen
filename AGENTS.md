# AGENTS.md

Instructions for AI coding agents, and for anyone else changing this repo. The project rules (standard library only, Python 3.9+, synthetic fixtures, exit codes, nothing leaves the user's machine) are in [CONTRIBUTING.md](CONTRIBUTING.md). Follow them.

## Workflow: issue → pull request → squash merge

1. **Start from an issue.** Every change begins with a GitHub issue that states the problem and the agreed approach. Use an existing one or open one (`gh issue create`). Report security problems through [SECURITY.md](SECURITY.md), never in a public issue.
2. **Branch from `main`.** Pull the latest `main` first, then create a branch named `<type>/<short-description>`, where type is one of `feat`, `fix`, `docs`, `refactor`, `test` or `chore`. Example: `fix/card-plural`. One issue per branch.
3. **Commit and test.** Use conventional commit messages (`fix: ...`, `docs: ...`). Before every push, run:

   ```bash
   python3 -W error -m unittest discover -s tests -t .
   sh -n install.sh
   ```

4. **Open a pull request** against `main`. Its title is a conventional commit message, because it becomes the squash commit. Fill in the pull request template and put `Closes #<issue>` in the body. Keep each pull request to one change.
5. **Get CI green and answer review.** Push fixes as new commits on the same branch.
6. **Squash merge.** The maintainer merges with squash merge, the only merge method this repo allows, and GitHub then deletes the branch. Agents do not merge pull requests.

## Never

- Push directly to `main`.
- Commit anything from `evals/private/`, real chat logs, personal posts or credentials.
- Merge a pull request yourself, or use merge commits or rebase merges.
