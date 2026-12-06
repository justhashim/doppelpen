# Design: rename soundslikeme → doppelpen, new logo, README rewrite

Date: 2026-12-06 · Status: approved

## Intent
A web search for "soundslikeme" turns up many similar projects, so the tool is hard to find and easy to confuse with others. The new name should tell people what the tool does: an agent skill that makes the AI write and talk like you. The current README is also hard to scan.

New name: **doppelpen** (doppelgänger + pen). Tagline: **"AI that writes and talks like you."**

## Name selection (record)
- 16 candidates were checked against GitHub, npm and the web. Writeprint, mytone, writeslikeme, inmyvoice and voicetwin are taken by active products. ownwords and ownhand have small same-space repos.
- Naming research (Fogel's *Producing OSS*, opensource.com, INTA, npm guidelines) favours a suggestive coined name plus a descriptive tagline. Plain descriptive phrases are weak to protect and hard to search.
- Final checks on doppelpen: .com and .org free (.dev likely free); free on npm, PyPI and crates.io, as a GitHub user, and on Homebrew; no command clash; no trademark found. Minor: "doppel" is a German prefix ("Doppelpass" is a football term), which is harmless.
- The runner-up, inmywords, was rejected: its .com and .org are taken, and the live software mark INWORDS is close.

## Goals
- Every live reference uses doppelpen, and the test suite passes.
- The GitHub repo becomes `justhashim/doppelpen` (GitHub redirects the old URL).
- Logo A (Twin nibs) is in the README, readable in light and dark mode.
- The README follows the structure below.

## Non-goals
- No migration path or compatibility alias for existing users, because there are none.
- Registering doppelpen.com and announcing the rename are left to the owner.

## Anti-goals
- Regenerated before/after samples must be genuine model outputs, not hand-edited text.
- Nothing is pushed and the repo is not renamed without the owner's explicit OK.
- Historical docs (`docs/superpowers/specs/2026-12-06-soundslikeme-design.md`, `docs/superpowers/plans/2026-12-06-soundslikeme-v1.md`) are not rewritten.
- `evals/private/` is not touched by the rename.

## Approaches considered
1. **One-pass rename on a branch** (chosen): there are no users, so a clean sweep is simplest.
2. Rename plus an old-name alias or shim for the command and store path: rejected, since it only adds clutter with no users.
3. Rebrand only the README and keep the internal name: rejected, because the command, folders and package would still say soundslikeme.

## Design
### 1. Rename
- `skills/soundslikeme/` → `skills/doppelpen/`; the Python package `skills/.../scripts/soundslikeme/` → `.../scripts/doppelpen/`
- `sl.py` → `dp.py`
- The `/soundslikeme` command → `/doppelpen`; `.claude-plugin/plugin.json` and `marketplace.json`; `install.sh`; `.github/` CI and issue templates; README, CONTRIBUTING, `evals/` (not `evals/private/`), `tests/`
- Any `SOUNDSLIKEME_*` env vars → `DOPPELPEN_*`; the store path `~/.soundslikeme` → `~/.doppelpen`
- Case variants: soundslikeme → doppelpen, SoundsLikeMe/Soundslikeme → Doppelpen, SOUNDSLIKEME → DOPPELPEN

### 2. Logo (direction A, Twin nibs)
- A solid ink fountain-pen nib beside its exact horizontal mirror, outlined in vermilion `#e04e39`.
- Deliverables in `docs/images/`: `logo.svg` (light: dark ink), `logo-dark.svg` (dark: light ink `#e6edf3`), `icon.svg` (square).
- The wordmark text is converted to paths, so it doesn't depend on fonts. GitHub serves SVGs as `<img>`, so `currentColor` can't be used; the light and dark versions are separate files switched with `<picture>`.

### 3. README structure
1. Centered `<picture>` logo, about 160px (light and dark sources), tagline, 3 badges (CI, License, Python), and a link bar (Install · Quick start · How it learns · Privacy)
2. A two- or three-sentence pitch and a short before/after blockquote
3. The voice-card image (`docs/images/voice-card.png`), centered
4. Install: `###` per route/agent, with fenced `bash` blocks; the manual `install.sh` route in `<details>`
5. Quick start
6. Why it exists and how it learns
7. Privacy
8. The command reference and full A/B/C examples, each in `<details>`
9. Status, Contributing, Credits, License

### 4. Samples (a Claude worker, after agy's README rewrite)
- Regenerate A (plain Claude draft), B (A run through blader/humanizer) and C (doppelpen with the author's trial profile) under the new name, all on one Claude model so the comparison is fair, keeping the captions truthful.
- The original "facts about why it was built" were never saved, so they are rebuilt from the current C draft and committed as `evals/samples/announce-facts.md`, which makes the comparison reproducible.

### 5. Profile move (agy, by the owner's explicit choice)
- Move `~/.soundslikeme` → `~/.doppelpen` after the rename is merged.

## Workers
- opencode (deepseek-v4.1-flash-free): the mechanical rename, tests, git chores
- agy (gemini-4-hydrogen): logo finishing, the README rewrite, the profile move
- Claude worker (Opus model): sample regeneration, which uses private profile data
- Opus: reviews each result (diff, test output, rendered README) before reporting or pushing

## Left to the builder
- The exact wording of the pitch and blockquote, drawn from existing README content
- Badge URLs after the repo rename
