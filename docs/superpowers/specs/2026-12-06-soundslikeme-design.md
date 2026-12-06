# soundslikeme: design

Name: **soundslikeme** (chosen by the author; free on GitHub, PyPI and npm as of 2026-12-06). Date: 2026-12-06.

## Intent and why

An open-source tool that makes AI write social posts in the user's *own* voice, learned from writing they already have, and that gets better every time they fix a draft.

Origin story (the author's own itch, used in the launch): AI-written LinkedIn posts came out generic. A humanizer (blader/humanizer, 77.4k stars, created Jan 2026) removed the AI feel but did not add the author's personality back: the one-liner jokes, self-deprecating humour, and specific moments in their Medium posts. The author then built a personal skill (`~/.agents/skills/hashim-voice`) trained on their Medium and LinkedIn writing plus drafts they rated. It got close, but 2–3 sentences per post still felt off and were fixed by hand.

The author's goal for the project is recognition: a tool many developers actually use (aspiration: 10k+ GitHub stars). That means the target audience is developers who use AI coding agents and post on LinkedIn, X, or blogs.

### What sets it apart (the edge)

**Headline pitch: "the writing skill that learns from every edit you make."**

1. **Learns from corrections (the headline).** The 2–3 sentences a user rewrites are the best signal and are currently thrown away by every tool found. soundslikeme stores each (draft line → user's rewrite) pair, uses it straight away as an example, and turns repeated patterns into rules. The README should show this visibly: post 1 needed 3 fixes, post 5 needed 0.
2. **Zero-effort cold start from chat history (table stakes, not unique).** soundslikeme reads the user's own typed messages from Claude Code, Codex, Gemini CLI, and Cursor history (locally) so it works within minutes of install.
3. **Measures itself.** A `check` step flags lines that don't sound like the user, and `show` reports sentences changed per post over time.

Humanizers remove AI tells. soundslikeme adds the person back and keeps learning. It does not compete as "another humanizer".

### Prior art (checked 2026-12-06)

- **blader/humanizer**: 77.4k stars, created Jan 2026. Fixed rule list removing AI tells. Proves writing skills can win huge; owns the "humanizer" slot.
- **shibu0x/parrot**: 1 star, created Oct 2026. Very close to this design: learns from messages typed into many coding agents, stdlib Python extract/stats/check/eval scripts, imports Medium/Substack/X/LinkedIn posts, `/parrot tweet|linkedin|rewrite|check`. It does **not** learn from the user's corrections. Lesson: the chat-history idea alone didn't get traction; quality, story and launch matter. Read its README for parsing coverage ideas; don't copy code without following its MIT license.
- **charlie947/social-media-skills**: 4.9k stars. Social-post skills; proves demand among developers.
- **joshferrara/ghostwriter** (19 stars), **IST-DASLab/PanzaMail** (305), assorted humanizer forks (0–60).

## Goals

- Posts mode in v1: LinkedIn posts, X posts/threads, short blog/Medium pieces.
- Working profile in under 5 minutes from install, using chat history alone; published posts optional but recommended.
- Learn from each corrected draft; quality should visibly improve over a few posts.
- Everything local: nothing is ever uploaded, no telemetry, ever. The only network use is downloading the user's own public posts on request (see "Network rule" below).
- Modes are extensible: adding a mode (README, email, PR description) later means adding one file, not changing the core.
- Success metric: **sentences the user changes per post**. Baseline with hashim-voice is 2–3. Target 0–1 after a few corrections.

## Non-goals (v1)

- Modes other than posts (planned later via the mode mechanism).
- Fine-tuning or running a local model.
- A GUI or web app.
- Posting to LinkedIn/X automatically.
- Non-English and code-mixed voice (Manglish, Hinglish). Planned as a v2 headline: a large Indian developer audience writes this way and no tool found handles it.

## v1 feature set: differentiators and table stakes (author approved 2026-12-06)

Checked against parrot, social-media-skills, ghostwriter, humanizer, Spiral, My Writing Twin, HyperWrite, Typefully, Taplio.

**Differentiators (not found in any competitor checked):**

1. **Learns from in-chat feedback.** When the user reacts to a draft in the conversation ("line 2 is cringe, make it drier", or retypes a sentence), the skill records the before/after pair and the instruction in `corrections.jsonl` automatically, without a separate command. This is the main way corrections get captured, since most users never edit a draft file. `learn` on an edited draft file remains as a second path.
2. **Learns from what was actually posted.** The user can paste the final posted text, or when new posts are later imported from Medium/X, the tool matches them to saved drafts (by similarity and date) and records the differences as corrections. Matches are shown for confirmation before they're used.
3. **Humour dosage.** `stats.json` measures how often the user jokes in their real posts (e.g. jokes per post, where they land: opener, middle, last line) and the skill matches that rate. `check` flags drafts with more jokes than the user's normal range. Directly addresses the caricature anti-goal.
4. **"Can you tell which one is mine?" quiz.** Generates a shareable quiz: 3 of the user's real posts plus 1 written by soundslikeme on a similar topic, shuffled. Output is a single self-contained HTML file the user can share (no hosting by the tool). Results the user records feed the README evidence and the user's own eval.
5. **Shareable voice card.** A "Wrapped"-style summary of the user's writing habits from `stats.json` (pet words, habits they never use like "delve", how posts usually end, humour rate). Output is a self-contained HTML card plus a PNG-friendly layout for screenshots, with a small soundslikeme credit/link. This is the growth loop: the author has no large audience yet, so the tool must spread itself. Must contain no private text, only aggregate stats and words the user approves.

**Table stakes (competitors have these; needed, not differentiating):**

6. **Multi-agent install:** Claude Code, Codex, Gemini CLI, Cursor at minimum, via `npx skills add` and a Claude Code plugin marketplace entry. Chat-history extraction covers the same agents (parrot covers 9; match its main ones).
7. **Separate voice per platform:** LinkedIn, X, and blog each get their own section in the profile, weighted by real posts from that platform when available.
8. **Portable profile export:** `soundslikeme export` writes a compact voice guide to paste into ChatGPT, Claude.ai, or Cursor rules.
9. **Story interview, never invent:** for each post the skill asks 2–3 sharp questions to get the real moment (what happened, who, the honest or embarrassing part) before drafting, like hashim-voice's "find the moment" step.

## Anti-goals (failure even if it technically works)

- Output that merely strips AI tells and stays generic. That's humanizer's job; soundslikeme must add personality.
- Caricature: forcing a joke into every line, overusing the user's pet phrases.
- Inventing anecdotes, people, numbers, or events. Personal posts must be built from real moments the user provides; if missing, the skill asks.
- Any of the user's chat logs, code, or secrets leaving the machine or ending up in the profile.
- Positioning as "bypass AI detectors". The pitch is "sounds like you", not evasion.

## Constraints

- Python 3.9+, standard library only (sqlite3, json, re, difflib, etc.). No pip dependencies.
- Linux and macOS in v1.
- License: MIT.
- All learned state is plain, human-readable files (Markdown/JSONL/JSON) the user can read, edit, or delete.
- The skill follows the Agent Skills `SKILL.md` format so it works in Claude Code first and in other agents that support skills.
- Any text adapted from blader/humanizer or Wikipedia's "Signs of AI writing" must be credited (humanizer is MIT).

## Approaches considered

| Approach | Trade-off | Decision |
|---|---|---|
| **A. Skill only** (SKILL.md + reference files; the agent reads chat history itself) | Simplest install. But reading months of logs in-conversation is slow, token-expensive, non-repeatable, and secret-stripping relies on the model remembering. | Rejected |
| **B. Skill + small local stdlib Python CLI** | CLI does deterministic work (extract, redact, sample, stats, diff, check); skill does the writing and judgment. Fast, repeatable, private. More to build and test. | **Chosen by the author** |
| Fine-tune a local model on the user's writing | Best fidelity in theory; needs a GPU and clean exports. Prior art: PanzaMail 305 stars, writer-cli 0. | Dropped |
| Standalone web app | Developers star tools they install; also conflicts with "data never leaves the machine". | Dropped |

## Design (decided parts)

### Pieces

1. **`voice` CLI** (stdlib Python) — mechanical work.
2. **Skill** (`SKILL.md`) — drafting workflow and judgment.
3. **Modes** — `modes/posts.md` in v1 (platform notes for LinkedIn, X, blog). Future modes are sibling files.
4. **Store** — `~/.soundslikeme/`, plain files.

### CLI commands

- **`voice init`**
  - Discovers sources: Claude Code (`~/.claude/projects/**/*.jsonl`), Codex (`~/.codex/sessions/**`), Cursor (its local SQLite state DB), Gemini CLI (its local session files). Shows what it found and asks before reading.
  - `--add <path>` adds published writing (Markdown/text files or a folder): Medium posts, LinkedIn posts.
  - Extracts only text the user typed. Drops: tool output, assistant text, pasted blocks, code blocks, stack traces, file paths, URLs with tokens, very short/command-like messages ("yes", "go with B"), duplicates.
  - Redacts secrets and personal data (API keys, tokens, emails, phone numbers) before anything is stored.
  - Writes `samples/prompts.jsonl` (selected, representative messages), `samples/writing/` (published posts), and `stats.json` (sentence length distribution, punctuation habits such as em dash/semicolon use, casing, slang and abbreviations like "idk", common openers, emoji use).
  - The skill then reads a bounded selection (samples + stats) and writes `profile.md`: humour style, rhythm, recurring moves, words they'd never use. The user can edit it.
  - Chat prompts inform word choice, humour, and rhythm. Published posts inform structure (hooks, story arc, endings). Both are needed.
- **`voice learn <draft-id>`**
  - Every draft the skill produces is saved as `drafts/<id>.md`. The user edits that file in place (or pastes their final version).
  - `learn` diffs the draft against the edited version at sentence level and appends pairs to `corrections.jsonl`.
  - Recurring patterns are distilled into a "Learned rules" section of `profile.md` (by the skill, with the user seeing what changed).
- **`voice check <file>`**
  - Deterministic pass: compares the draft to `stats.json` and banned patterns from the profile; flags specific sentences with a reason.
  - The skill adds a judgment pass on top ("would this person say this?").
- **`voice show`**
  - What was read (counts per source), what was kept, what was redacted, current profile and rules. This is also the privacy proof for users.

### Skill workflow (posts)

1. Get the real moment from the user (what happened, who, the honest part). Never invent; ask if missing.
2. Load `profile.md`, `modes/posts.md`, relevant corrections, and a few matching samples.
3. Draft.
4. Run `voice check`, revise flagged lines.
5. Save the draft and tell the user how to `learn` after they edit it.

### Dogfooding and evaluation

- First test corpus: the author's own data in `~/.agents/skills/hashim-voice/` (voice sample, rated posts, existing evals) and their own Claude Code history.
- Eval: held-out real posts; blind comparison of generated vs. real by the author and an LLM judge; track sentences changed per post over time.
- The author's personal writing must not be committed to the public repo unless they explicitly choose to.

### Launch notes (not v1 build scope, but shapes the README)

- README leads with a before/after: generic AI → humanizer → soundslikeme, on the same prompt, then the "fixes per post" curve dropping over 5 posts, then quiz results and an example voice card.
- A short demo GIF of `voice init` reading chat history and the privacy summary from `voice show`.
- Privacy statement up front, using the exact claim under "Network rule" (never "nothing leaves your machine").
- Launch post written with soundslikeme itself. Channels: Show HN, r/ClaudeAI, X, LinkedIn.

## Calls made after the builder check (Claude's calls, author can override)

- **Privacy line.** The `voice` CLI never uploads anything (see "Network rule" below). The skill does show the agent's model a small, redacted selection of samples (for writing `profile.md`, drafting, and the judgment pass). That's acceptable because those messages were already sent to the same provider when the user first typed them. The README must not claim "nothing leaves your machine"; use the claim under "Network rule". `voice show` lists exactly what the skill can load.
- **Eval.** The eval harness is a development tool in `evals/` in the repo, not part of the shipped CLI, so the no-network rule doesn't apply to it. It runs through the agent (Claude Code) as the LLM judge, the same way hashim-voice's evals do. The real-world metric (sentences changed per post) comes from the author's own posts, tracked automatically through `corrections.jsonl` (`voice show` reports the average). Building the harness is in v1 scope, kept small: about 5 held-out real posts.
- **Learned rules need approval.** Each correction is used straight away as an example. A *rule* is proposed only when the same kind of fix shows up 2 or more times, and the user approves it (one yes/no) before it's added to `profile.md`. Rules are stored one per line with the corrections they came from, so a bad rule can be removed with `voice rules rm <n>`. Reason: a silent bad rule would skew every future draft.
- **Language.** English only in v1. Messages that aren't mostly English (including Manglish and other mixed-script text) are skipped during extraction, and `voice show` reports how many were skipped. Other languages may come later.
- **Published-post import (author request: Medium, X, LinkedIn).** Supported sources, no logins ever used:
  - **Medium:** a profile URL (public RSS feed, recent posts), single post URLs, or Medium's export zip (all posts, HTML).
  - **X:** single post URLs (public embed endpoint, no login) or the user's X data archive (`tweets.js`, all posts). Retweets are skipped automatically.
  - **LinkedIn:** no public way to read posts without logging in, which the tool never does. Supported via LinkedIn's own data export ("Get a copy of your data", which includes the user's posts), or by pasting post text.
  - Plain text, Markdown, and HTML files also work.
- **Authorship check (author's rule).** Before any imported post is used, the tool lists them (date + first line) and asks the user to confirm which ones they wrote themselves. Anything not confirmed is skipped. Posts written with AI help count as not theirs, because learning from them would teach the AI voice back. Confirmations are saved so the tool doesn't ask twice. For big exports, the list is shown in pages and can be confirmed in bulk.
- **Network rule (updated).** The CLI never uploads anything. The only network use is downloading the user's own public posts from links they give, on a command they run. Chat history is never sent anywhere by the CLI. README claim: *"soundslikeme never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it."*
- **Command name.** The CLI command is `soundslikeme` and the store is `~/.soundslikeme/`, not the generic `voice`, to avoid PATH clashes. (The `voice <cmd>` names above mean `soundslikeme <cmd>`.) Users mostly trigger it from chat with `/soundslikeme`, so the long command name is rarely typed. The GitHub description and topics carry the search phrases: "humanizer", "sounds like me", "write in my voice", "Claude Code skill", "LinkedIn posts".

## Left to the builder

- Package layout and distribution (e.g. `pipx`/`uv tool install`, plus installing the skill via a Claude Code plugin marketplace).
- Exact secret/PII redaction patterns and the message-selection heuristic.
- The `check` scoring method.
- Cursor, Codex and Gemini CLI log parsing details (formats change; isolate each source behind a small adapter).
- Draft id format and store layout details beyond what's above.
- Test strategy (redaction must be tested hard).
