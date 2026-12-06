# soundslikeme

The writing skill that learns from every edit you make.

[![CI](https://github.com/justhashim/soundslikeme/actions/workflows/ci.yml/badge.svg)](https://github.com/justhashim/soundslikeme/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Setup](#30-second-setup) | [Quick start](#quick-start) | [Why](#why-it-exists) | [How it learns](#how-it-learns) | [Privacy](#privacy) | [Commands](#command-reference) | [Status](#status)

The same prompt each time: "Write a LinkedIn post announcing soundslikeme", plus the same facts about why it was built.

| Plain AI draft (A) | soundslikeme (C) |
| --- | --- |
| I'm excited to share something I've been building: soundslikeme, an open source skill that learns how you write.<br><br>It started with a frustration. I'd been writing LinkedIn posts with AI, but they always came out generic and plain. I wanted whatever I put out to have personality. | My LinkedIn posts sounded like they were written by nobody.<br><br>I wrote them with AI. They came out generic and plain. I wanted whatever I make to have personality.<br><br>So I tried a humanizer.<br><br>The writing got better. It was still missing my touch. |

A: plain Claude draft, no voice context. B: A run through [blader/humanizer](https://github.com/blader/humanizer). C: soundslikeme with the author's profile, from his chat history and one Medium post. The full A, B and C are [below](#full-before-and-after).

## 30-second setup

Choose one route.

Claude Code plugin marketplace:

    /plugin marketplace add justhashim/soundslikeme
    /plugin install soundslikeme@soundslikeme

Agent skills CLI:

    npx skills add justhashim/soundslikeme

Clone and symlink into every agent skill folder that exists (`~/.claude/skills`, `~/.codex/skills`, `~/.gemini/skills`, `~/.agents/skills`, `~/.cursor/skills`):

    git clone https://github.com/justhashim/soundslikeme
    cd soundslikeme
    ./install.sh

`./install.sh --uninstall` removes only the symlinks it made. It never overwrites a real file or folder.

Then, in your agent, run:

    /soundslikeme setup

## Quick start

1. Run `/soundslikeme setup`. It tells you which agents' histories it found and asks before reading them. You can then import your posts and confirm which ones are yours.
2. Run `/soundslikeme post linkedin <topic>`.
3. Answer its 2 or 3 questions: what happened, who was involved, the honest or embarrassing part. It never invents people, numbers or dates.
4. Read the draft. Tell it what to change.
5. It applies the change and records each sentence you fixed. If the same kind of fix keeps coming up, it proposes a plain-English rule. You approve or decline it, and approved rules apply to future drafts.

## Why it exists

The author wrote LinkedIn posts with AI, and they sounded generic. A humanizer helped, but it cut the one-liner jokes and self-deprecating humour that make his writing his. Even a personal voice skill got 2 or 3 sentences per post wrong, and he fixed them by hand every time.

So the edits became the training data.

[blader/humanizer](https://github.com/blader/humanizer) removes AI tells, and it does that well. It doesn't learn you. soundslikeme starts from your own writing and keeps learning from your corrections.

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

Everything lives in `~/.soundslikeme/` (override with `SOUNDSLIKEME_HOME`). `show` prints what was read, skipped, redacted and learned, and the number of fixes per post, so you can see whether you need fewer as the rules build up.

## Voice card and quiz

`card` makes a shareable 1080x1350 card of your writing habits from aggregate stats. Words from your chat only appear if you pick them with `--words`. This one was made without `--words`.

![Voice card for the author: typical sentence length, words never written, jokes per post](docs/images/voice-card.png)

`quiz` makes a "which one is mine?" page to send to friends. It mixes three of your confirmed posts with one generated draft, and they have to guess which is the draft. Make it with `quiz --real <id1,id2,id3> --generated <draft_id>`.

## Full before and after

The prompt and how each version was made are described at the top.

<details>
<summary>A: plain AI draft</summary>

> I'm excited to share something I've been building: soundslikeme, an open source skill that learns how you write.
>
> It started with a frustration. I'd been writing LinkedIn posts with AI, but they always came out generic and plain. I wanted whatever I put out to have personality.
>
> I tried a humanizer. The writing improved, but it was still missing my touch. My Medium writing is full of one-liner jokes and self-deprecating humour, and that's what makes it feel authentic and personal. The AI drafts never captured it.
>
> So I trained a personal skill on my Medium and LinkedIn writing. Even then, 2-3 sentences in every post felt off, and I fixed them by hand every time.
>
> That's when the idea clicked: what if the prompts I type every day, and the fixes I make, could teach it?
>
> That's soundslikeme. It learns from:
> - Your chat history
> - Every edit you make to a draft
>
> It's open source, works with Claude Code, Codex, Gemini CLI and Cursor, and nothing is uploaded.
>
> If you've ever felt like AI writes for a version of you that doesn't exist, give it a try:
> https://github.com/justhashim/soundslikeme
>
> #OpenSource #AI #Writing #DeveloperTools

</details>

<details>
<summary>B: A run through blader/humanizer</summary>

> I've been building soundslikeme, an open source skill that learns how you write.
>
> I used to write my LinkedIn posts with AI. They came out generic and plain, and I wanted my posts to have some personality.
>
> A humanizer helped a little. The writing got better but still lacked my touch. My Medium posts have one-liner jokes and self-deprecating humour, and they read as personal. The AI drafts had none of that.
>
> Next I trained a personal skill on my Medium and LinkedIn writing. Two or three sentences in every post still felt off, and I fixed them by hand each time.
>
> So I tried using the prompts I type every day, and the fixes I make, to teach it. That became soundslikeme. It learns from your chat history and from every edit you make.
>
> It is open source and works with Claude Code, Codex, Gemini CLI and Cursor. Nothing is uploaded.
>
> https://github.com/justhashim/soundslikeme
>
> #OpenSource #AI #Writing #DeveloperTools

</details>

<details>
<summary>C: soundslikeme</summary>

> My LinkedIn posts sounded like they were written by nobody.
>
> I wrote them with AI. They came out generic and plain. I wanted whatever I make to have personality.
>
> So I tried a humanizer.
>
> The writing got better. It was still missing my touch.
>
> My Medium posts have one-liner jokes and self-deprecating humour. They feel like me. The AI posts didn't.
>
> So I trained a personal skill on my Medium and LinkedIn writing.
>
> Better. Still, 2 or 3 sentences in every post felt off.
>
> I fixed them by hand. Every time.
>
> Then I had an idea. I type prompts every day, and I make fixes every day. Why not teach it with those?
>
> That became soundslikeme.
>
> It learns from your chat history and from every edit you make.
>
> It's open source. It works with Claude Code, Codex, Gemini CLI and Cursor. Nothing is uploaded.
>
> Yes, I built a whole tool so I could stop editing by hand.
>
> https://github.com/justhashim/soundslikeme

</details>

## Privacy

soundslikeme never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it.

Secrets, emails, phone numbers and URLs that carry tokens are redacted from chat messages before anything is stored.

## Command reference

The agent runs these for you. You can also run them yourself from the repo root: `python3 skills/soundslikeme/scripts/sl.py <command>`.

| Command | What it does |
| --- | --- |
| `setup` | Read chat history and store your messages. `--dry-run` counts files only; `--sources` limits the agents. |
| `samples` | Print writing samples as Markdown. |
| `import` | Add your posts from files, pasted text (`-`), Medium, or X and LinkedIn archives. Needs `--platform` for files. |
| `posts pending` | List posts waiting for your check. |
| `posts list` | List your posts with their IDs; `--status confirmed` for the ones that count. |
| `posts confirm` / `posts reject` | Mark posts as yours or not, by ID or `--page N`. |
| `stats` | Recompute your voice stats and print a summary. |
| `humor` | Record how many jokes a confirmed post has. |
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

Exit codes: `0` success, `1` a user error such as bad arguments or a failed import, `2` soundslikeme is not set up yet.

## Status

v0.1. Posts mode (LinkedIn, X, blog and Medium) comes first, and more modes are planned. Works as a skill in Claude Code, Codex, Gemini CLI and Cursor. Requires Python 3.9 or newer, with no third-party packages.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) to propose a change. To report a security problem, see [SECURITY.md](SECURITY.md).

The evals in `evals/` measure whether `check` separates your posts from generic AI posts, and whether a generated draft passes as yours in a blind test. They run on your own data, which stays in `evals/private/` and is never committed. See [evals/README.md](evals/README.md). Run the tests with:

    python3 -W error -m unittest discover -s tests -t .

## Credits

- Wikipedia, ["Signs of AI writing"](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) (WikiProject AI Cleanup, CC BY-SA). The AI-tell phrase list in `skills/soundslikeme/scripts/soundslikeme/data/ai_phrases.txt` draws on it.
- [blader/humanizer](https://github.com/blader/humanizer) (MIT). Also a source for the AI-tell phrase list.
- Related work: [shibu0x/parrot](https://github.com/shibu0x/parrot) covers similar ground for chat-history voice extraction. No code from it is used here.

## License

MIT. See [LICENSE](LICENSE).
