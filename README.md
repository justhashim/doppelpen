# soundslikeme

[![CI](https://github.com/justhashim/soundslikeme/actions/workflows/ci.yml/badge.svg)](https://github.com/justhashim/soundslikeme/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

The writing skill that learns from every edit you make.

soundslikeme is a skill for Claude Code, Codex, Gemini CLI and Cursor. It reads your chat history and the posts you point it to, learns how you write (sentence length, punctuation, words you use and never use, how you open and close), then drafts and rewrites posts in that voice. When you fix a draft, it records the change and turns repeated fixes into rules.

## Before and after

<!-- Placeholder: replace with a real example once the author approves one. -->

(coming soon: the same prompt through a generic AI draft, then through humanizer, then through soundslikeme, with the author's approval)

## Fixes per post

<!-- Placeholder: the curve of edits per post over time. Filled from real use, not estimated. -->

(coming soon: how many sentences the author changes per post, over the first posts)

## Quiz and voice card

<!-- Placeholder: quiz result and an example voice card from dogfooding, with the author's approval. -->

(coming soon: quiz result and example voice card)

## Install

Choose one.

Agent skills CLI:

    npx skills add justhashim/soundslikeme

Claude Code plugin marketplace:

    /plugin marketplace add justhashim/soundslikeme

Symlink into every agent skill folder that exists (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.agents/skills`, `~/.cursor/skills`):

    git clone https://github.com/justhashim/soundslikeme
    cd soundslikeme
    ./install.sh

`./install.sh --uninstall` removes only the symlinks it made. It never overwrites a real file or folder.

Then, in your agent, run `/soundslikeme setup`.

Requires Python 3.9 or newer. There are no third-party packages.

## How it learns

- **Chat history.** `setup` reads your messages from local agent session logs (Claude Code, Codex, Gemini CLI, Cursor where available). Only English messages you wrote are kept. Code, pasted text, commands and very short messages are skipped. Secrets, emails, phone numbers and URLs that carry tokens are redacted before anything is stored.
- **Your posts.** `import` reads posts you point it to: a Medium export or profile, a LinkedIn or X archive, or files and pasted text. Imported posts wait in a queue. You confirm each one as yours before it counts, so text someone else wrote, or AI-written text you did not write, does not shape your voice.
- **Your corrections.** `draft` saves a draft. `correct`, `learn` and `posted` record the sentences you change, including the version you actually publish. Repeated corrections become rules you approve or decline with `rules`.

Everything lives in `~/.soundslikeme/` (override with `SOUNDSLIKEME_HOME`). Nothing is uploaded.

## Privacy

soundslikeme never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it.

## Commands

The agent runs these for you. You can also run them yourself from the repo root: `python3 skills/soundslikeme/scripts/sl.py <command>`.

| Command | What it does |
| --- | --- |
| `setup` | Read chat history and store your messages. `--dry-run` counts files only; `--sources` limits the agents. |
| `samples` | Print writing samples as Markdown. |
| `import` | Add your posts from files, pasted text (`-`), Medium, or X and LinkedIn archives. Needs `--platform` for files. |
| `posts` | List pending posts, then `posts confirm` or `posts reject` them. |
| `stats` | Recompute your voice stats and print a summary. |
| `humor` | Record how many jokes a confirmed post has. |
| `draft` | Save a draft so your fixes can be learned. |
| `correct` | Record one sentence you fixed in a draft. |
| `learn` | Learn from your edits to a draft. |
| `posted` | Learn from the version you actually published. |
| `rules` | Approve, decline or remove learned rules. |
| `check` | Flag sentences in a draft that do not match your habits. `--json` for machine output. |
| `show` | What was read, skipped, redacted and learned. |
| `export` | Print a paste-ready voice guide for other AI tools. |
| `card` | Make a shareable 1080x1350 card of your writing habits. |
| `quiz` | Make a "which one is mine?" quiz to send to friends. |

Exit codes: `0` success, `1` a user error such as bad arguments or a failed import, `2` soundslikeme is not set up yet.

## Development

The evals in `evals/` measure whether `check` separates your posts from generic AI posts, and whether a generated draft passes as yours in a blind test. They run on your own data, which stays in `evals/private/` and is never committed. See [evals/README.md](evals/README.md).

    python3 -W error -m unittest discover -s tests -t .

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change. To report a security problem, see [SECURITY.md](SECURITY.md).

## Credits

- Wikipedia, ["Signs of AI writing"](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) (WikiProject AI Cleanup, CC BY-SA). The AI-tell phrase list in `skills/soundslikeme/scripts/soundslikeme/data/ai_phrases.txt` draws on it.
- [blader/humanizer](https://github.com/blader/humanizer) (MIT). Also a source for the AI-tell phrase list.
- Related work: [shibu0x/parrot](https://github.com/shibu0x/parrot) covers similar ground for chat-history voice extraction. No code from it is used here.

## License

MIT. See [LICENSE](LICENSE).
