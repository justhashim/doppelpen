# soundslikeme v1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship soundslikeme v1: an agent skill plus a stdlib Python CLI that learns a user's writing voice from their AI chat history and their own published posts, writes LinkedIn/X/blog posts in that voice, and learns from every correction.

**Architecture:** The repo is a Claude Code plugin whose single skill folder (`skills/soundslikeme/`) is self-contained: `SKILL.md` drives the agent, and `scripts/sl.py` runs the bundled `soundslikeme` Python package for all mechanical work (extract, redact, import, stats, corrections, check, share files). The CLI never calls an LLM; judgment (profile writing, drafting, labelling jokes and correction kinds) is the skill's job. All state lives in plain files under `~/.soundslikeme/`.

**Tech Stack:** Python 3.9+ standard library only (argparse, json, re, sqlite3, csv, zipfile, html.parser, xml.etree, urllib, difflib, unittest). No runtime or test dependencies.

**Spec:** `docs/superpowers/specs/2026-12-06-soundslikeme-design.md`

## Global Constraints

- Python ≥ 3.9 compatible: `from __future__ import annotations` in every module, `Optional[...]` in runtime-evaluated positions, no `match`. Developed on 3.14.
- Standard library only, for runtime and tests. Tests use `unittest`; run with `python3 -m unittest discover -s tests -t .` from the repo root.
- Linux and macOS.
- License MIT. `data/ai_phrases.txt` credits Wikipedia "Signs of AI writing" and blader/humanizer (MIT). If any code is adapted from shibu0x/parrot (MIT), credit it in a header comment and in README.
- Store root: `~/.soundslikeme/`, overridden by env `SOUNDSLIKEME_HOME`. Tests always set `SOUNDSLIKEME_HOME` to a temp dir.
- Nothing is ever uploaded and there is no telemetry. Network use exists only in `soundslikeme/importers/net.py`: HTTP GET, User-Agent `soundslikeme/<__version__>`, timeout 15 s.
- The user's real data is never committed: tests use synthetic fixtures only (fixtures modelled on real local logs must have their text rewritten), and `evals/private/` is gitignored.
- English only in v1: non-English and code-mixed messages are skipped and counted.
- CLI exit codes: `0` success, `1` user error (bad args, failed import), `2` store not initialised (message: `soundslikeme isn't set up yet. Run: soundslikeme setup`). No tracebacks for expected failures.
- `__version__ = "0.1.0"`; `REPO_URL = "https://github.com/OWNER/soundslikeme"` in `soundslikeme/__init__.py`, a known placeholder replaced when the GitHub repo is created (Task 15).
- README privacy claim, verbatim: *"soundslikeme never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it."* Never "nothing leaves your machine".

## Review Focus

1. **A session log being written while `setup` runs** (truncated last line, invalid JSON) → that line is skipped, the rest is read; no crash. Test in Task 3.
2. **A secret pasted mid-sentence in an otherwise good message** → the secret is replaced with `[REDACTED:<kind>]` and the message is kept. Test in Task 2.
3. **Re-running `setup`** → chat samples are rebuilt, but confirmed/rejected posts, drafts, corrections, humour notes and rules are untouched. Test in Task 5.
4. **Any command other than `setup`/`import`/`posts`/`--version` before setup** → exit 2 with the set-up message, no traceback. Test in Task 1.
5. **Network failure or a blocked page while importing** (timeout, 404, Medium bot wall) → exit 1 with a message suggesting the export file or pasting; no partial pending posts written for that source. Test in Task 6.

---

## File Structure

```
soundslikeme/                         (repo root = Claude Code plugin root)
  .claude-plugin/plugin.json          plugin manifest
  .claude-plugin/marketplace.json     single-plugin marketplace
  .gitignore                          evals/private/, __pycache__/, *.pyc
  LICENSE  README.md  install.sh
  skills/soundslikeme/
    SKILL.md                          agent workflow (Task 14)
    modes/posts.md                    LinkedIn / X / blog platform notes
    scripts/sl.py                     entry: puts scripts/ on sys.path, calls soundslikeme.cli.main()
    scripts/soundslikeme/
      __init__.py                     __version__, REPO_URL
      cli.py                          argparse dispatcher, exit codes
      store.py                        paths + json/jsonl helpers
      text.py                         split_sentences, words, normalize
      redact.py                       secret / PII redaction
      filters.py                      clean(): is this the user's own voice text?
      sources/__init__.py             Message, SOURCES registry, discover()
      sources/claude_code.py  codex.py  gemini.py  cursor.py
      extract.py                      setup pipeline: discover → read → clean → redact → dedupe
      sample.py                       pick representative chat samples
      importers/__init__.py           Post, post_id(), ImportFailed
      importers/net.py                fetch()
      importers/files.py  medium.py  x.py  linkedin.py
      posts.py                        pending / confirm / reject (authorship check)
      stats.py                        voice stats + humour
      drafts.py                       save drafts
      corrections.py                  correct / learn / posted / metric
      rules.py                        pending / add / decline / rm / profile block
      check.py                        draft flags
      report.py                       show + export
      share/card.py  share/quiz.py    self-contained HTML
      data/ai_phrases.txt             AI-tell phrases (credited)
      data/stopwords.txt              English stopwords
  tests/                              one test module per package module; fixtures/ synthetic
  evals/                              dev-only harness (Task 15); evals/private/ gitignored
  docs/superpowers/{specs,plans}/
```

`tests/__init__.py` inserts `skills/soundslikeme/scripts` into `sys.path` so tests import `soundslikeme`. A shared `tests/helpers.py` provides `TempHome` (a context manager / mixin that sets `SOUNDSLIKEME_HOME` to a fresh temp dir) and `run_cli(*args, stdin="") -> (code, stdout, stderr)` calling `cli.main(list(args))` with captured streams.

---

### Task 1: Repo scaffold, store, CLI skeleton

**Files:**
- Create: everything in the tree above that is a container: `.gitignore`, `LICENSE` (MIT, holder "Hashim"), `skills/soundslikeme/scripts/sl.py`, `scripts/soundslikeme/__init__.py`, `cli.py`, `store.py`, `text.py`, `tests/__init__.py`, `tests/helpers.py`
- Test: `tests/test_store.py`, `tests/test_cli.py`, `tests/test_text.py`

**Interfaces:**
- Produces:
  - `store.home() -> Path` (env `SOUNDSLIKEME_HOME` or `~/.soundslikeme`)
  - `class Store: def __init__(self, root: Optional[Path] = None)`; path properties: `prompts` (`samples/prompts.jsonl`), `extraction_report` (`samples/extraction_report.json`), `posts` (`writing/posts.jsonl`), `stats` (`stats.json`), `humor` (`humor.jsonl`), `profile` (`profile.md`), `drafts_dir` (`drafts/`), `drafts_index` (`drafts/index.jsonl`), `corrections` (`corrections.jsonl`), `rules` (`rules.jsonl`), `share_dir` (`share/`)
  - `Store.is_initialised() -> bool` (true when `extraction_report` exists); `Store.require_init() -> None` raises `NotInitialised`
  - `read_jsonl(path) -> list[dict]` (missing file → `[]`, bad lines skipped), `write_jsonl(path, rows)`, `append_jsonl(path, row)`, `read_json(path, default)`, `write_json(path, obj)`; all writes create parent dirs and are atomic (write temp file, `os.replace`)
  - `text.split_sentences(text: str) -> list[str]`, `text.words(text: str) -> list[str]`, `text.normalize(text: str) -> str` (lowercase, collapse whitespace, strip punctuation; used for dedupe and matching)
  - `cli.main(argv: Optional[list[str]] = None) -> int`; subcommands are registered by later tasks via `cli.COMMANDS: dict[str, Callable]` populated by each module's `register(subparsers)`; this task wires `--version` and the exit-code/NotInitialised handling only.

- [ ] **Step 1: Init git and commit the spec and plan**

```bash
cd ~/Code/oss/soundslikeme && git init -b main && git add docs && git commit -m "docs: soundslikeme design and v1 plan"
```

- [ ] **Step 2: Write failing tests**

```python
# tests/test_text.py
def test_split_sentences_on_punctuation_and_line_breaks(self):
    t = "I broke prod. Again!\nIt was a Friday?  Obviously..."
    self.assertEqual(split_sentences(t),
        ["I broke prod.", "Again!", "It was a Friday?", "Obviously..."])
def test_split_keeps_decimals_and_urls(self):
    self.assertEqual(split_sentences("v2.5 shipped at example.com today."),
        ["v2.5 shipped at example.com today."])
def test_normalize(self):
    self.assertEqual(normalize("  Hello,   WORLD!! "), "hello world")

# tests/test_store.py
def test_home_respects_env(self): ...      # SOUNDSLIKEME_HOME=tmp → Store().root == tmp
def test_read_jsonl_skips_bad_lines(self): # file '{"a":1}\n{bad\n{"a":2}' → [{"a":1},{"a":2}]
def test_write_json_is_atomic_and_creates_dirs(self): ...

# tests/test_cli.py
def test_version(self):        # run_cli("--version") → (0, "soundslikeme 0.1.0\n", _)
def test_uninitialised_exit_2(self):
    # register a dummy command that calls Store().require_init()
    code, out, err = run_cli("dummy")
    self.assertEqual(code, 2)
    self.assertIn("Run: soundslikeme setup", err)
    self.assertNotIn("Traceback", err)
```

- [ ] **Step 3: Run tests, confirm they fail**

Run: `python3 -m unittest discover -s tests -t . -v` → Expected: errors importing `soundslikeme`.

- [ ] **Step 4: Implement** the files above. `sl.py` adds its own directory to `sys.path` and calls `sys.exit(main())`. `split_sentences`: split after `.`, `!`, `?` runs (including `...`) when followed by whitespace, and on every newline; drop empty pieces; strip each.

- [ ] **Step 5: Run tests, confirm they pass**, also `python3 skills/soundslikeme/scripts/sl.py --version` prints `soundslikeme 0.1.0`.

- [ ] **Step 6: Commit** `feat: scaffold, store and CLI skeleton`

---

### Task 2: Redaction and voice filters

**Files:**
- Create: `redact.py`, `filters.py`, `data/stopwords.txt` (~150 common English function words)
- Test: `tests/test_redact.py`, `tests/test_filters.py`

**Interfaces:**
- Produces:
  - `redact.redact(text: str) -> tuple[str, dict[str, int]]` → (redacted text, counts per kind). Kinds and replacements: `[REDACTED:key]` (prefixes `sk-`, `sk-ant-`, `ghp_`, `gho_`, `github_pat_`, `xoxb-`, `xoxp-`, `AKIA`, `AIza`, plus any token of ≥32 chars of `[A-Za-z0-9_\-]` containing both letters and digits), `[REDACTED:jwt]`, `[REDACTED:private_key]` (PEM blocks), `[REDACTED:email]`, `[REDACTED:phone]` (`+` country code or 10+ digit runs with optional spaces/dashes), `[REDACTED:url]` (any URL containing `?` with `token|key|secret|sig|auth` in the query; other URLs kept).
  - `filters.clean(text: str) -> tuple[Optional[str], str]` → (cleaned text or `None`, reason). Reasons: `"ok"`, `"command"`, `"pasted"`, `"code"`, `"short"`, `"non_english"`. Steps in order: strip `<system-reminder>…</system-reminder>` and `<pasted_content…>…</pasted_content>` blocks; reject if text starts with `/` or contains `<command-name>`, `<local-command-stdout>` or `[Request interrupted` → `command`; remove fenced code blocks, inline code, lines that look like stack traces (`Traceback`, `  File "`, `at …(…:\d+)`) and file paths; if the original was mostly a paste (removed > 70% of characters) → `pasted`/`code`; fewer than 4 words left → `short`; `is_english()` false → `non_english`.
  - `filters.is_english(text: str) -> bool`: true when ≥ 4 words, non-ASCII letters < 10% of letters, and ≥ 15% of words are in `stopwords.txt`.

- [ ] **Step 1: Write failing tests**

```python
def test_secret_mid_sentence_is_redacted_and_message_kept(self):   # Review Focus 2
    t, counts = redact("ok so my key is sk-ant-api03-AbC123xyz789def456ghi and it still fails lol")
    self.assertIn("[REDACTED:key]", t)
    self.assertNotIn("sk-ant", t)
    self.assertEqual(counts, {"key": 1})
    self.assertEqual(clean(t)[1], "ok")
def test_email_phone_jwt_pem(self): ...       # one assertion per kind
def test_plain_url_kept_token_url_redacted(self): ...
def test_clean_reasons(self):
    cases = {
        "yes": "short",
        "/compact": "command",
        "<command-name>/model</command-name>": "command",
        "```py\nprint(1)\nprint(2)\nprint(3)\n```\nfix": "code",
        "enthaa ith sheriyaavunnilla machane": "non_english",
        "idk why but the build keeps failing on my machine": "ok",
    }
    for text, reason in cases.items():
        self.assertEqual(clean(text)[1], reason, text)
def test_clean_strips_system_reminder_keeps_user_text(self): ...
```

- [ ] **Step 2: Run, confirm fail.** `python3 -m unittest tests.test_redact tests.test_filters -v`
- [ ] **Step 3: Implement** both modules (compiled regexes at module level; stopwords loaded once via `importlib.resources`-free path relative to `__file__`).
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: redaction and voice filters`

---

### Task 3: Chat sources: Claude Code and Codex

**Files:**
- Create: `sources/__init__.py`, `sources/claude_code.py`, `sources/codex.py`
- Test: `tests/test_sources_claude_codex.py`, fixtures `tests/fixtures/claude_code/session.jsonl`, `tests/fixtures/codex/rollout.jsonl`

**Interfaces:**
- Produces:
  - `@dataclass Message: source: str; text: str; timestamp: Optional[str]; session: str`
  - Each source module: `NAME: str`; `find(user_home: Path) -> list[Path]`; `read(path: Path) -> Iterator[Message]` (a generator: reads line by line, never loads the whole file; invalid JSON lines skipped).
  - `sources.SOURCES: dict[str, module]` with keys `claude_code`, `codex`, `gemini`, `cursor` (last two added in Task 4); `sources.discover(user_home: Path) -> dict[str, list[Path]]` (only sources with files).

Format notes (verify against the real files under `~/.claude/projects` and `~/.codex/sessions` on the dev machine, then write synthetic fixtures with the same shapes):
- **Claude Code** `~/.claude/projects/*/*.jsonl`: yield records with `type == "user"` and `message.role == "user"`. `message.content` is a string or a list of blocks; use only `text` blocks. Skip records where `isMeta` is true, `isSidechain` is true (subagent prompts are written by the model, not the user), or any block is `tool_result`.
- **Codex** `~/.codex/sessions/**/rollout-*.jsonl`: yield `type == "event_msg"` records whose `payload.type == "user_message"` (text in `payload.message`). Skip texts starting with `<environment_context>` or `<user_instructions>`. Do not also read `response_item` user messages (duplicates).

- [ ] **Step 1: Write fixtures and failing tests**

```python
def test_claude_code_yields_only_typed_user_text(self):
    msgs = list(claude_code.read(FIX / "claude_code/session.jsonl"))
    self.assertEqual([m.text for m in msgs],
        ["honestly i have no idea why this works", "make the second line funnier"])
    # fixture also contains: assistant msg, tool_result, isMeta, isSidechain, list-content with a text block
def test_truncated_last_line_is_skipped(self):        # Review Focus 1
    # copy fixture to tmp and append '{"type":"user","message":{"ro'
    self.assertEqual(len(list(claude_code.read(tmp))), 2)
def test_read_is_lazy(self):
    self.assertIsInstance(claude_code.read(FIX / "claude_code/session.jsonl"), types.GeneratorType)
def test_codex_uses_event_msg_and_skips_injected_context(self): ...
def test_discover_finds_only_present_sources(self): # fake home with only .codex/sessions/... → {"codex": [...]}
```

- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.** Then a manual smoke check on real data (output not committed): `python3 -c "import sys; sys.path.insert(0,'skills/soundslikeme/scripts'); from soundslikeme.sources import claude_code as c; from pathlib import Path; import itertools; print(sum(1 for p in c.find(Path.home()) for _ in c.read(p)))"` prints a positive count.
- [ ] **Step 5: Commit** `feat: Claude Code and Codex history sources`

---

### Task 4: Chat sources: Gemini CLI and Cursor

Neither tool is installed on the dev machine. Build fixtures from each tool's documented/observed format; shibu0x/parrot's `scripts/extract.py` (MIT) is a useful reference for current paths and shapes. If code is adapted, credit it.

**Files:**
- Create: `sources/gemini.py`, `sources/cursor.py`
- Test: `tests/test_sources_gemini_cursor.py`, fixtures `tests/fixtures/gemini/logs.json`, `tests/fixtures/cursor/state.vscdb` (built by the test's `setUpClass` with `sqlite3`, not committed as binary)

**Interfaces:**
- Consumes: `Message`, the module contract from Task 3.
- Produces: `gemini` and `cursor` entries in `SOURCES`.

Format notes:
- **Gemini CLI**: `~/.gemini/tmp/*/logs.json` (JSON array; entries with `type == "user"`, text in `message`) and `~/.gemini/tmp/*/chats/*.json` if present (messages with `type == "user"`). The file is JSON, not JSONL: parse whole file; a corrupt file yields nothing (no crash).
- **Cursor**: `globalStorage/state.vscdb` under `~/.config/Cursor/User/` (Linux) or `~/Library/Application Support/Cursor/User/` (macOS). Open read-only (`sqlite3.connect("file:...?mode=ro", uri=True)`). Table `cursorDiskKV`, keys `LIKE 'bubbleId:%'`, JSON values with `type == 1` (user) and `text`. A locked or missing table yields nothing.

- [ ] **Step 1: Write failing tests**: user-only extraction for each; corrupt `logs.json` → `[]`; Cursor DB without `cursorDiskKV` → `[]`; `find()` checks both Linux and macOS paths.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: Gemini CLI and Cursor history sources`

---

### Task 5: `setup` and `samples`

**Files:**
- Create: `extract.py`, `sample.py`
- Modify: `cli.py` (register `setup`, `samples`)
- Test: `tests/test_extract.py`, `tests/test_sample.py`

**Interfaces:**
- Consumes: `sources.discover/SOURCES`, `filters.clean`, `redact.redact`, `text.normalize`, `Store`.
- Produces:
  - `extract.run(store: Store, user_home: Path, only: Optional[list[str]] = None) -> dict` → report `{"sources": {name: {"files": n, "read": n, "kept": n}}, "skipped": {reason: n}, "redacted": {kind: n}, "kept_total": n}`; writes `store.prompts` (rows `{"source", "text", "timestamp"}`, deduped by `normalize(text)`) and `store.extraction_report`. Touches no other store file.
  - `sample.select(texts: list[str], limit: int = 150) -> list[str]`: prefer 15–200 words, round-robin across sources, newest first within a source, skip near-duplicates (`normalize` prefix of 60 chars).
  - CLI `setup [--dry-run] [--yes] [--sources a,b]`: `--dry-run` prints per-source file counts and exits 0 without reading contents; otherwise asks `Read your messages from: <list>? [y/N]` on stdin unless `--yes`; prints the report summary.
  - CLI `samples [--limit 150] [--platform linkedin|x|medium|blog]`: prints a Markdown document: `## Chat samples` (from `sample.select`), (Task 6 adds a `## Posts (<platform>)` section with confirmed posts.)

- [ ] **Step 1: Write failing tests**

```python
def test_setup_writes_prompts_and_report(self):   # fake user_home with claude_code + codex fixtures
    report = extract.run(store, fake_home)
    self.assertEqual(report["kept_total"], len(read_jsonl(store.prompts)))
    self.assertGreater(report["skipped"]["short"], 0)
def test_rerun_keeps_learned_state(self):          # Review Focus 3
    extract.run(store, fake_home)
    for p in [store.posts, store.corrections, store.rules, store.humor, store.drafts_index]:
        write_jsonl(p, [{"keep": True}])
    extract.run(store, fake_home)
    for p in [store.posts, store.corrections, store.rules, store.humor, store.drafts_index]:
        self.assertEqual(read_jsonl(p), [{"keep": True}])
def test_dry_run_reads_nothing(self): ...           # store not initialised afterwards
def test_setup_declined_exits_0_writes_nothing(self): # stdin "n\n"
def test_select_limit_dedupe_round_robin(self): ...
```

- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: setup extraction and sample selection`

---

### Task 6: Post import (files, paste, Medium) and the authorship check

**Files:**
- Create: `importers/__init__.py`, `importers/net.py`, `importers/files.py`, `importers/medium.py`, `posts.py`
- Modify: `cli.py` (register `import`, `posts`; extend `samples` with the `## Posts (<platform>)` section from `posts.confirmed`)
- Test: `tests/test_import_files_medium.py`, `tests/test_posts.py`, fixtures `tests/fixtures/medium/export.zip` (built in `setUpClass`), `tests/fixtures/medium/feed.xml`

**Interfaces:**
- Produces:
  - `@dataclass Post: id: str; platform: str; text: str; date: Optional[str]; url: Optional[str]; origin: str` (`origin` ∈ `file|paste|medium_export|medium_feed|x_archive|x_url|linkedin_export`)
  - `post_id(platform: str, text: str) -> str` = first 12 hex of sha1 of `platform + "\n" + normalize(text)`
  - `class ImportFailed(Exception)` (message is user-facing)
  - `net.fetch(url: str) -> str` (GET, UA `soundslikeme/0.1.0`, timeout 15 s; any `URLError`, HTTP ≥ 400, or an HTML body containing a bot wall marker such as `cf-chl` or `Just a moment` raises `ImportFailed`)
  - `files.load(path: Path, platform: str) -> list[Post]` (.txt/.md as one post each; a file with lines `---` on their own splits into several; .html via `html.parser`, script/style dropped); `files.from_paste(text: str, platform: str) -> list[Post]` (split on `---` lines)
  - `medium.load_export(zip_path: Path) -> list[Post]` (`posts/*.html`, skip names starting `draft_`; body = text of `section[data-field="body"]` else `<body>`; date from filename prefix `YYYY-MM-DD`)
  - `medium.load_feed(profile_url: str) -> list[Post]` (accepts `https://medium.com/@user` and `https://user.medium.com`; reads `https://medium.com/feed/@user`; text from `content:encoded`)
  - `medium.load_post(post_url: str) -> list[Post]` (reads the author's feed and returns the item whose link matches; not found → `ImportFailed("...Medium only shares your latest posts this way. Use Medium's export file or paste the text.")`)
  - `posts.add_pending(store, posts: list[Post]) -> int` (new ids only; status `pending`); `posts.page(store, n: int, size: int = 20) -> list[dict]`; `posts.set_status(store, ids: list[str], status: str)` (`confirmed|rejected`); `posts.confirmed(store, platform: Optional[str] = None) -> list[Post]`. All stored in `store.posts` with fields of `Post` + `status`.
  - CLI `import <path-or-url-or-->... [--platform P]`: routes by input (`-` → paste from stdin, `.zip` → Medium export or X archive by contents, Medium URLs → feed/post, X URLs → Task 7, `Shares.csv` or LinkedIn export zip → Task 7, other files → `files.load` requiring `--platform`). Each source imports all-or-nothing. Prints `Added N posts. Confirm the ones you wrote yourself: soundslikeme posts pending`.
  - CLI `posts pending [--page N]` prints lines `<id>  <date or ---------->  <platform>  <first 60 chars>` and a footer explaining confirm/reject and that posts written with AI help should be rejected. `posts confirm <id>... | --page N`, `posts reject <id>... | --page N`.

- [ ] **Step 1: Write failing tests**

```python
def test_medium_export_skips_drafts_and_dates_posts(self): ...
def test_feed_parses_items(self):                  # patch net.fetch → feed.xml contents
def test_network_failure_is_clean(self):           # Review Focus 5
    with patch("soundslikeme.importers.net.urlopen", side_effect=URLError("timeout")):
        code, out, err = run_cli("import", "https://medium.com/@someone")
    self.assertEqual(code, 1)
    self.assertIn("export", err.lower())
    self.assertEqual(read_jsonl(Store().posts), [])
def test_bot_wall_raises_import_failed(self): ...
def test_pending_confirm_reject_flow(self):
    add_pending(store, [p1, p2, p3]); set_status(store, [p1.id], "confirmed"); set_status(store, [p2.id], "rejected")
    self.assertEqual([p.id for p in confirmed(store)], [p1.id])
    self.assertEqual(add_pending(store, [p1, p2, p3]), 0)   # remembered, never re-asked
def test_only_confirmed_posts_appear_in_samples(self): ...
```

- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: post import from files, paste and Medium with authorship check`

---

### Task 7: Post import: X and LinkedIn

**Files:**
- Create: `importers/x.py`, `importers/linkedin.py`
- Modify: `cli.py` import routing
- Test: `tests/test_import_x_linkedin.py`, fixtures `tests/fixtures/x/tweets.js`, `tests/fixtures/linkedin/Shares.csv`

**Interfaces:**
- Consumes: `Post`, `post_id`, `net.fetch`, `ImportFailed`, `posts.add_pending`.
- Produces:
  - `x.load_archive(path: Path) -> list[Post]`: accepts the archive zip or `tweets.js`; strips the `window.YTD.tweets.part0 = ` prefix; uses `tweet.full_text`, `created_at`, `id_str`; skips texts starting `RT @`; strips leading `@mentions`; drops results under 4 words; un-escapes HTML entities.
  - `x.load_url(url: str) -> list[Post]`: accepts `x.com` and `twitter.com` status URLs; GET `https://publish.twitter.com/oembed?url=<url>&omit_script=1`; text from the `<p>` inside the returned `html`. Failure → `ImportFailed` suggesting the X archive or pasting.
  - `linkedin.load_export(path: Path) -> list[Post]`: accepts the export zip or `Shares.csv`; uses columns `Date`, `ShareLink`, `ShareCommentary` (verify against a real export if the author can provide one; the fixture uses these headers); skips empty commentary (reshares without text).

- [ ] **Step 1: Write failing tests**: retweets skipped, mentions stripped, entities un-escaped; oEmbed parse with patched `fetch`; LinkedIn multi-line quoted commentary parsed intact; empty commentary skipped; all three land as `pending` via `run_cli("import", ...)`.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: X and LinkedIn post import`

---

### Task 8: Voice stats and humour

**Files:**
- Create: `stats.py`, `data/ai_phrases.txt` (one phrase or word per line, lowercase, header comment crediting sources; include at least: delve, tapestry, testament, landscape, game-changer, unlock, elevate, seamless, leverage, "in today's fast-paced", "it's not just", "let that sink in", "here's the thing", "i'm thrilled to announce", "humbled")
- Modify: `cli.py` (register `stats`, `humor`)
- Test: `tests/test_stats.py`

**Interfaces:**
- Consumes: `read_jsonl(store.prompts)`, `posts.confirmed`, `text.*`.
- Produces:
  - `stats.block(texts: list[str]) -> dict` with exactly these keys: `messages`, `words`, `sentence_len` {`p10`,`p50`,`p90`} (words per sentence), `para_len` {`p50`,`p90`} (sentences per paragraph), `per_1k_words` {`em_dash`,`semicolon`,`exclamation`,`question`,`ellipsis`,`emoji`}, `lowercase_start_ratio`, `top_words` (20 `[word, count]`, stopwords and words < 3 chars excluded), `openers` (10 `[first word, count]`), `slang` (counts for `idk, tbh, ngl, lol, lmao, imo, btw, gonna, kinda, ok, bro`), `never_used` (phrases from `ai_phrases.txt` with zero occurrences).
  - `stats.record_humor(store, post_id: str, jokes: int, where: list[str]) -> None` (`where` ⊆ `opener|middle|last`; appends to `store.humor`; same post_id replaces)
  - `stats.humor_summary(store, platform: Optional[str]) -> dict` → `{"posts_annotated", "jokes_per_post_mean", "jokes_per_post_max", "positions": {"opener","middle","last"}}`
  - `stats.build(store) -> dict` writes `store.stats` = `{"version": 1, "chat": block(chat texts), "platforms": {p: block(confirmed posts of p)} for p with ≥ 1 post, "humor": {"all": ..., p: ...}}`
  - CLI `stats` (rebuild and print a short human summary), `humor <post_id> --jokes N --where opener,last`.

- [ ] **Step 1: Write failing tests** with a small fixed corpus and exact expected numbers (e.g. 3 sentences of 4, 6, 8 words → `p50 == 6`; one em dash in 500 words → `em_dash == 2.0`; `never_used` contains `delve` when absent and not when present); humour: two posts with 1 and 3 jokes → mean 2.0, max 3; re-recording a post replaces it.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.** Percentiles by nearest-rank on sorted lists; empty input → zeros, not errors.
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: voice stats and humour dosage`

---

### Task 9: Drafts, corrections, and the fixes-per-post metric

**Files:**
- Create: `drafts.py`, `corrections.py`
- Modify: `cli.py` (register `draft`, `correct`, `learn`, `posted`)
- Test: `tests/test_corrections.py`

**Interfaces:**
- Consumes: `text.split_sentences`, `text.normalize`, `posts.confirmed`, `Store`.
- Produces:
  - `drafts.save(store, text: str, platform: str) -> str` → id `YYYYMMDD-HHMMSS-<4 hex>`; writes `drafts/<id>.md` (the user may edit it) and `drafts/<id>.orig.md` (never edited), appends `{"id","platform","created"}` to `drafts_index`.
  - `corrections.add(store, draft_id: str, before: str, after: str, note: str = "", kind: str = "", origin: str = "chat") -> dict` (`origin` ∈ `chat|file|posted`; row also has `created`). Unknown `draft_id` → `ValueError` → CLI exit 1.
  - `corrections.diff(original: str, final: str) -> list[tuple[str, str]]`: sentence-level `difflib.SequenceMatcher` over `split_sentences`; `replace` opcodes pair sentences in order (extra sentences pair with `""`); `delete` → `(s, "")`; `insert` → `("", s)`.
  - `corrections.learn(store, draft_id: str, final: Optional[str] = None, origin: str = "file") -> int` (final defaults to current `drafts/<id>.md`; adds one correction per pair; returns count; re-learning the same pair is a no-op).
  - `corrections.match_posted(store, max_days: int = 14, min_ratio: float = 0.5) -> list[dict]` → candidates `{"draft_id","post_id","ratio"}`: confirmed posts on the same platform dated within `max_days` after the draft, `SequenceMatcher(None, normalize(a), normalize(b)).ratio() >= min_ratio`, best post per draft, drafts already learned from a post excluded.
  - `corrections.fixes_per_post(store) -> list[dict]` → per draft in creation order: `{"draft_id", "fixes"}`, where fixes = number of distinct non-empty `before` sentences corrected.
  - CLI: `draft save --platform P <file|->` prints the id; `correct <draft_id> --before T --after T [--note T] [--kind K]`; `learn <draft_id> [--final FILE|-]`; `posted <draft_id> --final FILE|-` (origin `posted`); `posted --auto` lists candidates; `posted --accept <draft_id>:<post_id>` learns from that pair.

- [ ] **Step 1: Write failing tests**

```python
def test_diff_pairs_replaced_sentences(self):
    o = "I shipped a thing. It is amazing. Thanks all."
    f = "I shipped a thing. It mostly works. Thanks all."
    self.assertEqual(diff(o, f), [("It is amazing.", "It mostly works.")])
def test_learn_from_edited_draft_file(self): ...      # edit drafts/<id>.md, learn → 1 correction, origin "file"
def test_learn_twice_no_duplicates(self): ...
def test_chat_correction_records_note_and_kind(self): ...
def test_match_posted_finds_published_version(self): ... # confirmed post 3 days later, ratio ≥ .5
def test_match_posted_ignores_other_platform_and_old_posts(self): ...
def test_fixes_per_post(self):  # draft A: 3 corrections on 2 distinct sentences → 2; draft B: none → 0
```

- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: drafts, corrections and fixes-per-post metric`

---

### Task 10: Learned rules

**Files:**
- Create: `rules.py`
- Modify: `cli.py` (register `rules`)
- Test: `tests/test_rules.py`

**Interfaces:**
- Consumes: `read_jsonl(store.corrections)`.
- Produces:
  - Rule row in `store.rules`: `{"n": int (1-based, stable), "kind": str, "text": str, "avoid": Optional[str], "sources": [correction indexes], "status": "active"|"declined"|"removed"}`
  - `rules.pending(store, threshold: int = 2) -> list[dict]` → `{"kind", "count", "examples": [up to 3 {before, after, note}]}` for correction `kind`s (non-empty) with ≥ `threshold` corrections and no rule row of that kind.
  - `rules.add(store, kind: str, text: str, avoid: Optional[str] = None) -> dict`; `rules.decline(store, kind: str)`; `rules.remove(store, n: int)` (status `removed`); `rules.active(store) -> list[dict]`
  - `rules.render_profile_block(store) -> None`: rewrites the region between `<!-- soundslikeme:learned-rules:start -->` and `<!-- soundslikeme:learned-rules:end -->` in `profile.md` with `## Learned rules` and one numbered line per active rule; appends the markers if absent; creates `profile.md` with only the block if missing. Called after every add/remove.
  - CLI `rules pending | list | add --kind K --text T [--avoid PHRASE] | decline --kind K | rm N`.

- [ ] **Step 1: Write failing tests**: one correction of kind `too-formal` → no pending; two → pending with 2 examples; after `add` → not pending; `decline` → never pending again; `rm` drops it from the profile block; rendering preserves profile text outside the markers.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: learned rules with approval`

---

### Task 11: `check`

**Files:**
- Create: `check.py`
- Modify: `cli.py` (register `check`)
- Test: `tests/test_check.py`

**Interfaces:**
- Consumes: `read_json(store.stats)` (including its `humor` section), `rules.active`, `data/ai_phrases.txt`, `text.split_sentences`.
- Produces:
  - `@dataclass Flag: index: int; sentence: str; reason: str`
  - `check.check(text: str, stats: dict, rules: list[dict], platform: str, jokes: Optional[int] = None) -> list[Flag]`. Reference block = `stats["platforms"][platform]` if it has ≥ 5 messages, else `stats["chat"]`. Reasons (exact strings):
    - `length`: sentence word count > 1.5 × reference `p90` (and > 12 words)
    - `em_dash`, `semicolon`: sentence contains it and reference `per_1k_words` value < 0.5
    - `ai_phrase:<phrase>`: case-insensitive match from `ai_phrases.txt`, unless the phrase is absent from reference `never_used` (the user does use it)
    - `rule:<n>`: an active rule's `avoid` phrase appears
    - `humor_over` (index −1, sentence ""): `jokes` given and > `stats["humor"][platform]["jokes_per_post_max"]` (fallback `stats["humor"]["all"]`); skipped when that summary has fewer than 3 `posts_annotated`
  - CLI `check <file|-> --platform P [--jokes N] [--json]`: human output lists `line <index+1>: <reason>: <sentence>`; `--json` prints a list of Flag dicts; exit 0 whether or not there are flags.

- [ ] **Step 1: Write failing tests** with a hand-built stats dict: em dash flagged for a user with `em_dash: 0.0` and not for one with `3.0`; `delve` flagged only when in `never_used`; long sentence flagged at 1.5 × p90; rule `avoid` flagged with `rule:1`; `humor_over` only with ≥ 3 annotated posts; platform fallback to chat when the platform block is thin.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: draft check`

---

### Task 12: `show` and `export`

**Files:**
- Create: `report.py`
- Modify: `cli.py` (register `show`, `export`)
- Test: `tests/test_report.py`

**Interfaces:**
- Consumes: extraction report, `posts`, `stats`, `corrections.fixes_per_post`, `rules.active`, `profile.md`.
- Produces:
  - `report.show(store) -> str` with sections in this order: `What was read` (per source files/read/kept), `What was skipped` (per reason, including `non_english`), `What was redacted` (per kind), `Your posts` (confirmed/pending/rejected per platform), `What the skill can load` (paths of prompts.jsonl, confirmed posts, profile.md, stats.json, corrections.jsonl), `Fixes per post` (last 5 drafts and the average of those 5), `Learned rules` (active rules).
  - `report.export(store) -> str`: a paste-ready voice guide ≤ 4,000 characters: profile.md contents (minus the markers) + key numbers from stats (sentence length p50/p90, punctuation habits, slang used, never-used phrases, humour rate) + active rules. Truncates profile prose first if over budget.
  - CLI `show`; `export [--out FILE]` (stdout by default).

- [ ] **Step 1: Write failing tests**: section order; skipped `non_english` count shown; fixes-per-post average over the last 5; export ≤ 4,000 chars with a 10,000-char profile and still contains the rules.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: show and export`

---

### Task 13: Shareable voice card and quiz

**Files:**
- Create: `share/__init__.py`, `share/card.py`, `share/quiz.py`
- Modify: `cli.py` (register `card`, `quiz`)
- Test: `tests/test_share.py`

**Interfaces:**
- Consumes: `stats.json`, `stats.humor_summary`, `posts.confirmed`, drafts, `REPO_URL`.
- Produces:
  - `card.render(stats: dict, humor: dict, approved_words: list[str]) -> str`: one self-contained HTML file (inline CSS, no external requests, no JS needed), laid out at 1080×1350 for screenshots. Content: a headline stat, pet words (only `approved_words`), up to 5 `never_used` phrases ("You've never written…"), humour rate and how often posts end on a joke, typical sentence length, lowercase-start habit, em dash habit, footer `made with soundslikeme · <REPO_URL>`. No sentences or post text from the user ever appear.
  - `quiz.render(real: list[Post], generated: str, seed: int) -> str`: self-contained HTML (inline CSS/JS) showing 4 shuffled posts labelled A–D; clicking one reveals whether it was the AI-written one and shows which it was; the answer is not plain text in the page (store it base64-encoded). Requires exactly 3 real confirmed posts.
  - CLI `card [--words a,b,c] [--out FILE]` (default `share/card.html`; prints the path); `quiz --real id1,id2,id3 --generated <draft_id> [--out FILE] [--seed N]` (default `share/quiz.html`). Quiz with a non-confirmed post id → exit 1.

- [ ] **Step 1: Write failing tests**: card contains approved words and not unapproved `top_words`; card contains no text from `prompts.jsonl` (assert a distinctive fixture sentence is absent); card HTML has no `http` other than `REPO_URL`; quiz contains all 4 texts, the generated draft is not marked in plain text, same seed → same order; quiz rejects an unconfirmed post.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement.** Design the card to look good: use the frontend-design skill's guidance (distinctive type, not a generic gradient template). Check it by opening the file and taking a screenshot.
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Commit** `feat: shareable voice card and quiz`

---

### Task 14: The skill, install, and plugin packaging

**Files:**
- Create: `skills/soundslikeme/SKILL.md`, `skills/soundslikeme/modes/posts.md`, `install.sh`, `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`
- Test: `tests/test_packaging.py`

**Interfaces:**
- Consumes: every CLI command above, invoked as `python3 "<skill dir>/scripts/sl.py" <command>`.

`SKILL.md` requirements:
- Frontmatter `name: soundslikeme`; a description that triggers on writing or rewriting LinkedIn posts, X posts or threads, blog/Medium posts, "in my voice", "sound like me", "make this less AI", and `/soundslikeme`.
- Commands it handles: `/soundslikeme setup | post [linkedin|x|blog] <topic> | rewrite <text> | learn | posted | card | quiz | export | show`.
- **Setup flow:** run `setup --dry-run`, show the user which agents' histories were found, ask in chat, then `setup --yes`; offer to import their posts (Medium link/export, X links/archive, LinkedIn export, or paste) and walk them through `posts pending` page by page, reminding them to reject AI-assisted posts; run `samples`, then write `profile.md` (sections: how they sound, humour style, rhythm, recurring moves, words they'd never use, one section per platform with posts) keeping the learned-rules markers intact; for up to 10 confirmed posts, count jokes and where they land and record each with `humor`; run `stats`; show `show` output.
- **Post flow:** (1) ask 2–3 sharp questions to get the real moment (what happened, who, the honest or embarrassing part) and never invent people, numbers or events; (2) read `profile.md`, `modes/posts.md`, `samples --platform P --limit 40`, and recent corrections; (3) draft at the user's humour rate for that platform; (4) `draft save`, then `check --platform P --jokes N --json`, revise flagged lines, re-save; (5) show the draft and say they can just tell you what to change.
- **Learning from chat (the headline):** whenever the user asks for a change to a draft or rewrites a line, apply it, then call `correct <draft_id> --before … --after … --note "<their words>" --kind <short-kebab-label>` for each changed sentence, reusing existing kind labels where they fit. Then run `rules pending`; for each pending kind, propose one plain-English rule (with `--avoid` if it's a literal phrase) and add it only if the user says yes; `decline` otherwise.
- **After posting:** offer `posted <id> --final -` for the text they actually published, or `posted --auto` after importing new posts, confirming matches with the user.
- **Card:** show the top words and ask which they're happy to share before `card --words`. **Quiz:** pick 3 confirmed posts and a fresh draft on a similar topic.
- Privacy: say what will be read before reading; never paste raw chat samples back to the user unless asked.

`modes/posts.md`: per-platform notes (LinkedIn: hook in the first line, line breaks, no hashtag walls; X: single post ≤ 280 chars or a thread with numbered posts; blog: title + short sections). Platform conventions only; voice comes from the profile.

`install.sh`: symlinks `skills/soundslikeme` into each present agent skill directory (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.agents/skills`, `~/.cursor/skills`) and prints what it linked; never overwrites a non-symlink; `--uninstall` removes only its own symlinks. Also documented: `npx skills add <owner>/soundslikeme` and `/plugin marketplace add <owner>/soundslikeme`.

- [ ] **Step 1: Write failing tests**: `SKILL.md` frontmatter parses and has `name: soundslikeme`; every CLI command named in `SKILL.md` exists in `cli.COMMANDS`; `plugin.json`/`marketplace.json` are valid JSON with name `soundslikeme` and version `0.1.0`; `install.sh` run with `HOME=<tmp>` containing `.claude/skills` creates the symlink and `--uninstall` removes it.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Write the files.**
- [ ] **Step 4: Run, confirm pass.** Then a live check in Claude Code with a temp `SOUNDSLIKEME_HOME`: `/soundslikeme setup` → `/soundslikeme post linkedin <topic>` → ask for one change → confirm `corrections.jsonl` gained a row with `origin: "chat"`.
- [ ] **Step 5: Commit** `feat: soundslikeme skill, installer and plugin packaging`

---

### Task 15: Evals, dogfooding, and README

**Files:**
- Create: `evals/README.md`, `evals/discriminate.py`, `evals/blind_prepare.py`, `evals/blind_score.py`, `evals/judge_prompt.md`, `evals/data/generic_ai_posts.md` (10 synthetic generic-AI LinkedIn posts), `README.md`
- Modify: `soundslikeme/__init__.py` (`REPO_URL`, once the repo exists)
- Test: `tests/test_evals.py`

**Interfaces:**
- `evals/discriminate.py --real DIR --generic FILE` → prints accuracy of `check` flag counts at telling the user's real posts from generic AI posts (more flags = more AI-like; threshold = midpoint of the two means). Uses the current store's stats.
- `evals/blind_prepare.py --heldout DIR --generated DIR --out FILE [--seed N]` → JSON list of pairs `{"pair", "a", "b", "answer"}` plus a sheet without answers for the judge.
- `evals/blind_score.py --pairs FILE --verdicts FILE` → prints `fooled: k/n` (judge picked the generated post as the real one).
- `evals/judge_prompt.md`: prompt for running the blind test through Claude Code (`claude -p`), given the user's profile and the answerless sheet.

- [ ] **Step 1: Write failing tests** for `blind_prepare`/`blind_score` on synthetic data (same seed → same pairs; scoring counts correctly) and for `discriminate.py` separating two synthetic sets with different punctuation habits.
- [ ] **Step 2: Run, confirm fail.**
- [ ] **Step 3: Implement the eval scripts.**
- [ ] **Step 4: Run, confirm pass.**
- [ ] **Step 5: Dogfood on the author's data (nothing committed).** Copy the author's own Medium post (`~/.agents/skills/hashim-voice/references/voice-sample.md`) and other posts they confirm they wrote without AI help into `evals/private/heldout/` (the AI-assisted LinkedIn sample is excluded). Run `setup` on the real history with a real store, import and confirm posts, generate 5 drafts on held-out topics into `evals/private/generated/`, run `discriminate.py` and the blind test, and record results in `evals/private/results.md`. Report the numbers to the author; they decide what goes in the README.
- [ ] **Step 6: Write README.md** in this order: one-line pitch "The writing skill that learns from every edit you make."; before/after (generic AI → humanizer → soundslikeme, same prompt; placeholders until the author approves real examples); the fixes-per-post curve; quiz result and an example voice card (from dogfooding, with the author's approval); install (npx skills, plugin marketplace, install.sh); how it learns (chat history, your posts with the authorship check, your corrections); the privacy claim verbatim from Global Constraints; commands; credits (Wikipedia "Signs of AI writing", blader/humanizer, parrot if adapted); MIT license. GitHub topics to set: `humanizer`, `claude-code`, `claude-skills`, `agent-skills`, `writing`, `linkedin`, `ai-writing`, `voice`.
- [ ] **Step 7: Run the full suite** `python3 -m unittest discover -s tests -t . -v` → all pass.
- [ ] **Step 8: Commit** `feat: evals harness and README` (no push; publishing to GitHub is the author's call).
