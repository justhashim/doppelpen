<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" width="320" alt="doppelpen">
  </picture>
</p>
<p align="center"><b>AI that writes and talks like you.</b></p>

<p align="center">
  <a href="https://github.com/justhashim/doppelpen/actions/workflows/ci.yml"><img src="https://github.com/justhashim/doppelpen/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.9%2B-blue.svg" alt="Python 3.9+">
</p>

<p align="center"><a href="#install">Install</a> · <a href="#quick-start">Quick start</a> · <a href="#how-it-learns">How it learns</a> · <a href="#privacy">Privacy</a></p>

doppelpen is an open source agent skill that learns how you write from your chat history, your confirmed posts, and every edit you make to a draft. It works in Claude Code, Codex, Gemini CLI, and Cursor. Everything runs locally and nothing is uploaded.

The same prompt each time: "Write a LinkedIn post announcing doppelpen", plus the same facts about why it was built.

<!-- samples:start:short -->
**Plain AI draft (A):**

> I'm excited to share something I've been building: doppelpen 🚀
>
> For a while now, I've been using AI to help write my LinkedIn posts. But there was always a problem: the posts came out generic and plain. They didn't have any personality, and I want everything I create to feel like it's genuinely mine.

**doppelpen (C):**

> My LinkedIn posts were written by AI, and it showed.
>
> They came out generic and plain. I want the things I make to have some personality.
>
> So I tried a humanizer.
>
> The writing got better. It still didn't sound like me.
<!-- samples:end:short -->

A: plain Claude draft, no voice context. B: A run through [blader/humanizer](https://github.com/blader/humanizer). C: doppelpen with the author's profile, from his chat history and one Medium post. The full A, B and C are [below](#full-before-and-after). All three were generated with Claude Opus 5.5.

<p align="center">
  <img src="docs/images/voice-card.png" width="480" alt="Voice card for the author: typical sentence length, words never written, jokes per post">
</p>

`card` makes a shareable 1080x1350 card of your writing habits from aggregate stats (chat words only appear if you pick them with `--words`), and `quiz --real <id1,id2,id3> --generated <draft_id>` makes a "which one is mine?" page mixing three confirmed posts with one generated draft.

## Install

### Claude Code plugin

```bash
/plugin marketplace add justhashim/doppelpen
/plugin install doppelpen@doppelpen
```

### Skills CLI

```bash
npx skills add justhashim/doppelpen
```

<details>
<summary>Manual install (git clone)</summary>

Clone and symlink into every agent skill folder that exists (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.agents/skills`, `~/.cursor/skills`):

```bash
git clone https://github.com/justhashim/doppelpen
cd doppelpen
./install.sh
```

`./install.sh --uninstall` removes only the symlinks it made. It never overwrites a real file or folder.

</details>

Then, in your agent, run:

```bash
/doppelpen setup
```

## Quick start

1. Run `/doppelpen setup`. It tells you which agents' histories it found and asks before reading them. You can then import your posts and confirm which ones are yours.
2. Run `/doppelpen post linkedin <topic>`.
3. Answer its 2 or 3 questions: what happened, who was involved, the honest or embarrassing part. It never invents people, numbers or dates.
4. Read the draft. Tell it what to change.
5. It applies the change and records each sentence you fixed. If the same kind of fix keeps coming up, it proposes a plain-English rule. You approve or decline it, and approved rules apply to future drafts.

## Why it exists

The author wrote LinkedIn posts with AI, and they sounded generic. A humanizer helped, but it cut the one-liner jokes and self-deprecating humour that make his writing his. Even a personal voice skill got 2 or 3 sentences per post wrong, and he fixed them by hand every time.

So the edits became the training data.

[blader/humanizer](https://github.com/blader/humanizer) removes AI tells, and it does that well. It doesn't learn you. doppelpen starts from your own writing and keeps learning from your corrections.

## How it learns

- **Chat history.** `setup` reads your messages from local agent session logs (Claude Code, Codex, Gemini CLI, Cursor where available). Only English messages you wrote are kept. Code, pasted text, commands and very short messages are skipped.
- **Your posts.** `import` reads posts you point it to: a Medium export or profile, a LinkedIn or X archive, or files and pasted text. Imported posts wait in a queue. You confirm each one as yours before it counts, so text someone else wrote, or AI-written text you did not write, does not shape your voice.
- **Your corrections.** Sentences you change in a draft, including the version you actually publish, are recorded. Repeated corrections become rules you approve or decline.

| You say | What happens |
| --- | --- |
| "Write a LinkedIn post about..." | Asks 2 or 3 questions, reads your profile, samples and recent corrections, drafts, runs `check`, shows the draft. |
| "Rewrite this in my voice" | Rewrites your text, keeping every fact, then offers to apply changes. |
| "That line isn't me, make it..." | Applies the change, records the before and after, and proposes a rule if the fix repeats. |
| "I posted it" | Records the text you actually published, or matches it to a draft after you import it. |
| "Make my voice card" | Shows your top words, asks which you're happy to share, then writes the card. |
| "Quiz my friends" | Mixes three of your confirmed posts with one generated draft in a "which one is mine?" page. |
| "Export my voice for ChatGPT" | Prints a paste-ready voice guide, or writes it to a file. |

Everything lives in `~/.doppelpen/` (override with `DOPPELPEN_HOME`). `show` prints what was read, skipped, redacted and learned, and the number of fixes per post, so you can see whether you need fewer as the rules build up.

## Privacy

doppelpen never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it.

Secrets, emails, phone numbers and URLs that carry tokens are redacted from chat messages before anything is stored.

## Command reference

The agent runs these for you. You can also run them yourself from the repo root: `python3 skills/doppelpen/scripts/dp.py <command>`.

<details>
<summary>All commands</summary>

| Command | What it does |
| --- | --- |
| `setup` | Read chat history and store your messages. `--dry-run` counts files only; `--sources` limits the agents. |
| `samples` | Print writing samples as Markdown. |
| `import` | Add your posts or chat messages from files and pasted text (`-`), Medium, or X and LinkedIn archives. Needs `--platform` for files. |
| `posts pending` | List posts waiting for your check. |
| `posts list` | List your posts with their IDs; `--status confirmed` for the ones that count. |
| `posts confirm` / `posts reject` | Mark posts as yours or not, by ID or `--page N`. |
| `stats` | Recompute your voice stats and print a summary. |
| `humor` | Record how many jokes a confirmed post or chat message has. |
| `draft save` | Save a draft so your fixes can be learned. |
| `correct` | Record one sentence you fixed in a draft. |
| `learn` | Learn from your edits to a draft. |
| `posted` | Learn from the version you actually published. |
| `rules` | `pending`, `list`, `add`, `decline` or `rm` learned rules. |
| `check` | Flag sentences in a draft that do not match your habits. `--json` for machine output. |
| `show` | What was read, skipped, redacted and learned. |
| `export` | Print a paste-ready voice guide for other AI tools. |
| `card` | Make a shareable 1080x1350 card of your writing habits. |
| `quiz` | Make a "which one is mine?" quiz to send to friends. |

</details>

Exit codes: `0` success, `1` a user error such as bad arguments or a failed import, `2` doppelpen is not set up yet.

## Full before and after

<!-- samples:start:full -->
The prompt and how each version was made are described at the top.

<details>
<summary>A: plain AI draft</summary>

> I'm excited to share something I've been building: doppelpen 🚀
>
> For a while now, I've been using AI to help write my LinkedIn posts. But there was always a problem: the posts came out generic and plain. They didn't have any personality, and I want everything I create to feel like it's genuinely mine.
>
> My first attempt at fixing this was a humanizer tool. It definitely improved the writing, but it still didn't sound like me. My Medium posts are full of one-liner jokes and self-deprecating humour, and that's what makes them feel authentic. The AI-generated posts simply didn't capture that.
>
> Next, I trained a personal skill on my Medium and LinkedIn writing. This was a real step forward, but there were still 2 or 3 sentences in every post that felt off, and I found myself fixing them by hand every single time.
>
> That's when it clicked. I write prompts every day. I make edits every day. What if the tool could learn directly from those?
>
> That idea became doppelpen.
>
> doppelpen learns your voice from your chat history and from every edit you make, so the more you use it, the more it sounds like you.
>
> Key highlights:\
> ✅ Open source\
> ✅ Works with Claude Code, Codex, Gemini CLI and Cursor\
> ✅ Privacy-first: nothing is uploaded
>
> If you've ever felt that AI-written content doesn't quite sound like you, I'd love for you to give it a try and share your feedback!
>
> 🔗 https://github.com/justhashim/doppelpen
>
> #AI #OpenSource #Writing #DeveloperTools #ContentCreation

</details>

<details>
<summary>B: A run through blader/humanizer</summary>

> I built doppelpen because the LinkedIn posts I wrote with AI came out generic and plain. I want the things I make to have some personality.
>
> First I ran the posts through a humanizer. The writing improved, but it still didn't sound like me. My Medium posts have one-liner jokes and self-deprecating humour, and they feel like mine. The AI posts didn't.
>
> Next I trained a personal skill on my Medium and LinkedIn writing. That got closer, but 2 or 3 sentences in every post still felt off, and I fixed them by hand each time.
>
> I already type prompts and fix drafts every day, so I decided to teach the tool from those. doppelpen learns from your chat history and from every edit you make, so the more you use it, the closer it gets to how you write.
>
> It's open source, works with Claude Code, Codex, Gemini CLI and Cursor, and uploads nothing.
>
> If AI drafts never quite sound like you either, try it and tell me what it gets wrong.
>
> https://github.com/justhashim/doppelpen

</details>

<details>
<summary>C: doppelpen</summary>

> My LinkedIn posts were written by AI, and it showed.
>
> They came out generic and plain. I want the things I make to have some personality.
>
> So I tried a humanizer.
>
> The writing got better. It still didn't sound like me.
>
> My Medium posts have one-liner jokes and self-deprecating humour. Those feel like me. The AI posts didn't.
>
> So I trained a personal skill on my Medium and LinkedIn writing.
>
> Closer. But 2 or 3 sentences in every post still felt off.
>
> I fixed them by hand. Every time.
>
> Very efficient use of AI.
>
> I already type prompts every day, and I fix drafts every day. Why not teach it from those?
>
> That became doppelpen.
>
> It learns from your chat history and from every edit you make.
>
> It's open source and works with Claude Code, Codex, Gemini CLI and Cursor. Nothing is uploaded.
>
> https://github.com/justhashim/doppelpen

</details>
<!-- samples:end:full -->

## Status

v0.1. Writing modes cover LinkedIn, X, blog, Medium and casual group chat. Works as a skill in Claude Code, Codex, Gemini CLI and Cursor. Requires Python 3.9 or newer, with no third-party packages.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change. To report a security problem, see [SECURITY.md](SECURITY.md).

The evals in `evals/` measure whether `check` separates your posts from generic AI posts, and whether a generated draft passes as yours in a blind test. They run on your own data, which stays in `evals/private/` and is never committed. See [evals/README.md](evals/README.md). Run the tests with:

```bash
python3 -W error -m unittest discover -s tests -t .
```

## Credits

- Wikipedia, ["Signs of AI writing"](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) (WikiProject AI Cleanup, CC BY-SA). The AI-tell phrase list in `skills/doppelpen/scripts/doppelpen/data/ai_phrases.txt` draws on it.
- [blader/humanizer](https://github.com/blader/humanizer) (MIT). Also a source for the AI-tell phrase list.

## License

MIT. See [LICENSE](LICENSE).
