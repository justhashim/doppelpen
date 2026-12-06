# Rename to doppelpen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Rename the project from soundslikeme to doppelpen, add the Twin-nibs logo, rewrite the README to the agreed structure, regenerate the README samples, and move the owner's local store.

**Architecture:** One branch, `rename-doppelpen`, with one commit or more per task. The rename is a mechanical sweep with tests run after it. The logo and README are separate commits on the same branch. Samples are regenerated last, so the README text around them is final. Push, PR, repo rename and the profile move all wait for the owner's OK.

**Tech Stack:** Python 3.9+ stdlib (unittest), POSIX sh (`install.sh`), SVG, GitHub-flavoured Markdown.

**Spec:** `docs/superpowers/specs/2026-12-06-rename-to-doppelpen-design.md`

**Executors (per owner's CLAUDE.md):** Task 1 → opencode. Tasks 2, 3 and 6 → agy. Task 4 → Claude worker (Opus model). Task 5 → opencode for git/gh, run only after the owner's OK. Opus reviews every task's diff and output before the next starts.

## Global Constraints
- New name `doppelpen`; display case `Doppelpen`; env prefix `DOPPELPEN_`; store `~/.doppelpen`; repo `justhashim/doppelpen`.
- Tagline, verbatim: `AI that writes and talks like you.`
- Logo accent vermilion `#e04e39`; light ink `#1f2328`; dark ink `#e6edf3`.
- Do not modify: `docs/superpowers/specs/2026-12-06-soundslikeme-design.md`, `docs/superpowers/plans/2026-12-06-soundslikeme-v1.md`, `CHANGELOG.md` history entries (only add a new entry), anything in `evals/private/`.
- Test command (from CI): `python -W error -m unittest discover -s tests -t .` plus `sh -n install.sh`.
- No push, PR, `gh repo rename` or change outside the repo without the owner's explicit OK.

## Review Focus
1. **Leftover old name in a code path** (e.g. the store path or a CLI help string): `grep -rIi soundslikeme` over tracked files must hit only the allowed files. Pinned in Task 1, Step 4.
2. **`DOPPELPEN_HOME` override ignored:** setting the env var must change the store path. Pinned in Task 1, Step 1.
3. **`install.sh` linking under the old name:** the installer must create `doppelpen` links only. Covered by the existing `tests/test_packaging.py` once its expected name changes, Task 1.
4. **Logo invisible in GitHub dark mode:** the README must use `<picture>` with a `prefers-color-scheme: dark` source. Pinned in Task 3, Step 3.
5. **Broken README anchors after the restructure:** every `#anchor` link in the README must match a heading. Pinned in Task 3, Step 3.

---

### Task 1: Rename sweep (opencode)

**Files:**
- Move: `skills/soundslikeme/` → `skills/doppelpen/`; `skills/doppelpen/scripts/soundslikeme/` → `skills/doppelpen/scripts/doppelpen/`; `skills/doppelpen/scripts/sl.py` → `skills/doppelpen/scripts/dp.py`
- Modify: every tracked file `grep -rIil soundslikeme` lists, except the do-not-modify list (47 files today: `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `install.sh`, `.github/ISSUE_TEMPLATE/*`, `README.md`, `CONTRIBUTING.md`, `SKILL.md`, `evals/*.py`, `evals/*.md`, the package modules, `tests/*`). References to `sl.py` (9 today) become `dp.py`.
- Add: `docs/superpowers/specs/2026-12-06-rename-to-doppelpen-design.md` and `docs/superpowers/plans/2026-12-06-rename-to-doppelpen.md` (copied in from the brief folder); a CHANGELOG entry `Renamed from soundslikeme to doppelpen.`
- Test: `tests/test_store.py`

**Interfaces:**
- Produces: package `doppelpen` (import path `skills/doppelpen/scripts/doppelpen`), entry script `skills/doppelpen/scripts/dp.py`, `store.home() -> Path` returning `$DOPPELPEN_HOME` or `Path.home() / ".doppelpen"`, slash command `/doppelpen`.

- [ ] **Step 1: Update the store tests first**

In `tests/test_store.py`, the default-home assertion becomes `self.assertEqual(home(), Path.home() / ".doppelpen")`. Add `test_home_env_override`: with `DOPPELPEN_HOME` set to a temp dir (patch `os.environ`), `home() == Path(tmp)`.

- [ ] **Step 2: Run them to see them fail**

Run: `python -W error -m unittest tests.test_store -v`. Expected: FAIL (it still returns `.soundslikeme` and ignores `DOPPELPEN_HOME`).

- [ ] **Step 3: Do the rename**

`git mv` the three paths, then replace case variants in order: `SOUNDSLIKEME` → `DOPPELPEN`, `SoundsLikeMe`/`Soundslikeme` → `Doppelpen`, `soundslikeme` → `doppelpen`, and `sl.py` → `dp.py`. In `plugin.json`, set `homepage` and `repository` to `https://github.com/justhashim/doppelpen`. Leave the README's three sample blocks (A, B, C quoted text) unchanged; Task 4 replaces them.

- [ ] **Step 4: Verify**

Run: `python -W error -m unittest discover -s tests -t .` → `OK`. Run: `sh -n install.sh` → no output.
Run: `git grep -Il soundslikeme`. Expected: only the do-not-modify files, the two new rename docs, `CHANGELOG.md`, and `README.md`. Then `git grep -n soundslikeme README.md` must hit only lines inside the sample blocks.

- [ ] **Step 5: Commit**

`git commit -m "refactor: rename soundslikeme to doppelpen"`, with the design and plan docs in a separate first commit, `docs: rename design and plan`.

### Task 2: Logo files (agy)

**Files:**
- Create: `docs/images/logo.svg`, `docs/images/logo-dark.svg`, `docs/images/icon.svg`
- Source: the approved direction A in the brief folder (`a-twin-nibs.svg`, `a-icon.svg`); outlined letter paths from `c-wordmark.svg`

- [ ] **Step 1: Build the files**
  - `logo.svg`: the A lockup. The black nib and wordmark use `#1f2328`; the mirrored outline nib uses `#e04e39`. The wordmark is outlined `<path>`s reusing the letterforms from `c-wordmark.svg`, with both "p"s in plain ink and no raised red copy.
  - `logo-dark.svg`: identical, but ink is `#e6edf3`.
  - `icon.svg`: the square nibs only, ink `#1f2328`.
  - No `<text>`, no `currentColor`, no external refs.
- [ ] **Step 2: Verify**
  - Run: `grep -c "<text\|currentColor" docs/images/*.svg` → `0` for every file.
  - Run: `rsvg-convert -w 480 -b '#0d1117' docs/images/logo-dark.svg -o /tmp/d.png` and `rsvg-convert -w 32 docs/images/icon.svg -o /tmp/i.png`. Opus views both PNGs: the wordmark must read "doppelpen" and the nibs must be distinct at 32 px.
- [ ] **Step 3: Commit:** `git commit -m "docs: add doppelpen logo"`

### Task 3: README rewrite (agy)

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 2's `docs/images/logo.svg` and `logo-dark.svg`; Task 1's names (`/doppelpen`, `dp.py`, `justhashim/doppelpen`).
- Produces: sample blocks wrapped in `<!-- samples:start -->` … `<!-- samples:end -->` (both the short before/after near the top and the full A/B/C `<details>`), which Task 4 replaces.

- [ ] **Step 1: Restructure** into this exact section order:
  1. Centered header: `<p align="center"><picture>` with `<source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">` and `<img src="docs/images/logo.svg" width="160" alt="doppelpen">`; the tagline; 3 badges (CI, License, Python 3.9+); a link bar (Install · Quick start · How it learns · Privacy).
  2. A two- or three-sentence pitch, then a short before/after blockquote (keep the current sample text for now, inside the marker).
  3. `docs/images/voice-card.png`, centered at width 480, with a one-line caption about `card` and `quiz`.
  4. `## Install`: `###` per route (Claude Code plugin, Skills CLI), each a fenced `bash` block; the clone + `./install.sh` route inside `<details>`.
  5. Quick start · 6. Why it exists + How it learns · 7. Privacy (text unchanged)
  8. The command reference table and the full A/B/C examples, each inside `<details>`.
  9. Status, Contributing, Credits, License.

  Keep all existing facts and commands. Remove nothing except duplicated wording. Convert every 4-space-indented code block to a fenced block.
- [ ] **Step 2: Verify**
  - Run: `grep -nE '^    [^ ]' README.md` → no code lines left indented, outside lists.
  - Run a short Python check that every `](#x)` anchor matches a GitHub slug of a heading, and prints `anchors ok`.
  - Run: `grep -c 'prefers-color-scheme: dark' README.md` → `1`.
  - Opus renders it with `gh api -X POST /markdown -F text=@README.md -f mode=gfm` and reviews the HTML and the order.
- [ ] **Step 3: Commit:** `git commit -m "docs: restructure README"`

### Task 4: Regenerate samples (Claude worker, Opus model)

**Files:**
- Create: `evals/samples/announce-facts.md` (the facts list and the exact prompt)
- Modify: `README.md`, only between the sample markers

- [ ] **Step 1: Rebuild the facts.** Extract the factual claims from `evals/private/trial-store/drafts/20261206-083408-728f.orig.md` (the original C draft) as a bullet list, with the name changed to doppelpen. The prompt is `Write a LinkedIn post announcing doppelpen` plus that list. Save both to `evals/samples/announce-facts.md`.
- [ ] **Step 2: Generate all three on one Claude model:**
  - A: the prompt plus the facts, with no voice context.
  - B: A rewritten by following https://github.com/blader/humanizer `SKILL.md`.
  - C: the doppelpen `post` flow from `skills/doppelpen/SKILL.md`, with `DOPPELPEN_HOME` set to a temp copy of `evals/private/trial-store`, answering the flow's questions from the facts list only.
- [ ] **Step 3: Replace the marked blocks** with the new A/B/C (the short pair near the top uses A and C). Keep the captions truthful: name the model in a caption line ("All three by Claude <model>").
- [ ] **Step 4: Verify.** `git diff README.md` changes only marker-enclosed lines. `git grep -n soundslikeme README.md` → no hits. No text from the profile other than the generated posts appears in the diff.
- [ ] **Step 5: Commit:** `git commit -m "docs: regenerate README samples under the new name"`

### Task 5: Publish (opencode, owner's OK needed first)

- [ ] **Step 1:** Opus reviews the whole branch diff and the test run, then asks the owner for the OK to push and rename.
- [ ] **Step 2:** `gh repo rename doppelpen -R justhashim/soundslikeme --yes`; `git remote set-url origin git@github.com:justhashim/doppelpen.git`; push `rename-doppelpen`; open a PR titled `Rename to doppelpen, add logo, restructure README`.
- [ ] **Step 3: Verify:** `gh pr checks` → all pass; `gh repo view justhashim/doppelpen --json name` → `doppelpen`.

### Task 6: Move the owner's store (agy, after the PR merges)

- [ ] **Step 1:** `test ! -e ~/.doppelpen && mv ~/.soundslikeme ~/.doppelpen`
- [ ] **Step 2: Verify:** `ls ~/.doppelpen` shows `samples` and `stats.json`, and `~/.soundslikeme` no longer exists. No agent skill folder has a `soundslikeme` link (checked 2026-12-06: none).
