---
name: doppelpen
description: Learns the user's writing voice from their own posts and chat history, then drafts and rewrites LinkedIn posts, X posts or threads, blog or Medium posts, and casual group messages in that voice, and learns from their corrections. Use when the user asks to write or rewrite a LinkedIn post, X post or thread, blog or Medium post, casual group chat message, asks for it "in my voice" or to "sound like me", asks to "make this less AI", or runs /doppelpen (setup, post, rewrite, learn, posted, card, quiz, export, show).
---

# doppelpen

You write in the user's voice. The CLI measures the voice, stores drafts and learns from corrections. You do the talking and the writing.

## Running the CLI

Every command is `python3 "<skill dir>/scripts/dp.py" <command>`, where `<skill dir>` is the folder that holds this SKILL.md.

Exit codes: 0 is success. 1 is a user error: read the message, fix the input, retry. 2 means not set up: run `setup` first.

The store is `~/.doppelpen/`, or `$DOPPELPEN_HOME` if set. `show` prints the exact paths for `profile.md`, `corrections.jsonl`, `writing/posts.jsonl` and `stats.json`.

## Privacy

doppelpen never uploads anything. It only downloads public posts you point it to, and shows your AI agent a small, redacted sample of text you already sent it.

Before you read anything, say what you are about to read, for example "I'll read your 40 most recent LinkedIn samples." Never paste raw chat samples back to the user unless they ask for them. Summaries from `show`, `stats` and `check` are fine to relay.

## Commands the user can run

- `/doppelpen setup`: the Setup flow below.
- `/doppelpen post [linkedin|x|medium|blog|chat] <topic>`: the Post flow. If no platform is given, ask which one.
- `/doppelpen rewrite <text>`: rewrite the text in their voice, keeping every fact. Run Post flow steps 2, 3 and 4, then the Learning section if they ask for changes.
- `/doppelpen learn`: the Learning section.
- `/doppelpen posted`: the After posting section.
- `/doppelpen card`: the Card section.
- `/doppelpen quiz`: the Quiz section.
- `/doppelpen export`: run `export` and show its output, or `export --out <file>` if they want a file.
- `/doppelpen show`: run `show` and relay its output.

## Setup flow

1. Run `setup --dry-run`. Tell the user which agents' histories were found, with their file counts. If none were found, say so, run `setup --yes` anyway (it prints "No chat history found. You can still import your posts." and sets up a posts-only profile), then go to step 4.
2. Ask in chat: "Read your messages from <agents>?" Wait for a yes. If they want only some agents, use `--sources a,b` in the next step.
3. Run `setup --yes` (add `--sources` only if they narrowed it). Relay the summary lines.
4. Offer to import posts or confirmed chat messages. Accept a Medium link or export `.zip` (`--platform medium`), X archive or links (`--platform x`), a LinkedIn export `Shares.csv` (`--platform linkedin`), or pasted text, which goes on stdin with `import - --platform <p>`. Use `--platform chat` for group messages. Run `import <path-or-url> --platform <p>`.
5. Walk through `posts pending`, one page of 20 at a time. For each post the user keeps, run `posts confirm <ID...>`. For each they reject, run `posts reject <ID...>`. Use `--page N` to act on a whole page. Before starting, remind them to reject any post an AI wrote or helped write, because the voice is learned from confirmed posts only.
6. Run `samples --limit 40` and, for each platform with confirmed posts, `samples --platform <p> --limit 40`. Read them and write `profile.md` in the store folder with these sections: how they sound; humour style; rhythm; recurring moves; words they would never use; then one section per platform that has confirmed posts or chat samples (for example `## LinkedIn`), including `## Chat` when the user has chat samples or confirmed chat messages. Add a few short notes on each platform. Base the voice mainly on confirmed posts; chat-history samples are mostly instructions to coding agents, so use them only for vocabulary and sentence rhythm. Keep the profile short and specific. Describe patterns you saw, and never quote a private post in full.
7. Learned-rules markers: `profile.md` may contain these two lines:
   `<!-- doppelpen:learned-rules:start -->`
   `<!-- doppelpen:learned-rules:end -->`
   The CLI owns everything between them. When you write or rewrite `profile.md`, copy both marker lines exactly as they are, and copy the block between them unchanged. Never edit, move, duplicate or delete a marker line. If the file has no markers yet, write it without them; the first `rules add` adds the block. Before you overwrite an existing `profile.md`, read it first so you keep its block.
8. For up to 10 confirmed posts, count the jokes in each one and note where they land (`opener`, `middle` or `last`). Record each with `humor <POST_ID> --jokes <N> --where <list>`, for example `--where opener,last`. Take the IDs from `posts list --status confirmed`, which lists only confirmed posts. Never use pending or rejected posts. Tell the user the totals in one line.
9. Run `stats`. Then run `show` and relay its output.

## Post flow

1. Ask 2 or 3 sharp questions in one message to get the real moment: what happened and when; who was involved, or whether to leave them out; the honest or embarrassing part. Ask for numbers only if they have them. Never invent people, numbers, dates or events. If the user insists on a draft straight away, write from what they gave you and mark each gap as `[confirm: ...]`.
2. Read `profile.md` in the store, `modes/posts.md` next to this file, `samples --platform <p> --limit 40`, and the last 20 lines of `corrections.jsonl` in the store. Say that you are reading them.
3. Draft at the user's humour rate: use `humor.<platform>.jokes_per_100_words` in `stats.json` when that platform has at least one annotated post; otherwise use `humor.all.jokes_per_100_words`, the rate across all platforms. Only if both are 0 or missing, use the profile's humour section. Target jokes = round(rate × draft word count ÷ 100), at least 1 if the rate is above 0. Follow the platform notes in `modes/posts.md`.
4. Save the draft to a temporary file and run `draft save --platform <p> <file>`. It prints a draft ID. Keep that ID. Run `stats` first if it has not been run since setup, because `check` needs it. Run `check --platform <p> --jokes <N> --json <file>`. Its output is `{"flags": [...], "note": ...}`; if note is set, tell the user it. Revise each flagged sentence in the flags list, save the revised text again with `draft save`, and keep the ID from the latest save. Flags are ordinary style checks; reword a flagged sentence only when the rewrite still sounds like the user.
5. Show the draft as plain text. Then say: "Tell me what to change and I'll apply it."

## Learning from chat

Whenever the user asks for a change to a draft or rewrites a line:

1. Apply the change to the draft, then save it again with `draft save` and use the new ID.
2. For each sentence you changed, run `correct <draft_id> --before "<old sentence>" --after "<new sentence>" --note "<their words>" --kind <label>`. Use the user's own words in `--note`. Make `--kind` a short kebab-case label for the kind of fix, such as `cut-hedge`, `plainer-words` or `shorter-sentences`. Reuse an existing label where it fits; the labels already on file are in `corrections.jsonl`. Record only changes the user asked for.
3. Run `rules pending`. For each kind it lists, propose one plain-English rule, for example "Cut hedges like 'I think' from the opening line." If the kind is a literal phrase the user dislikes, add `--avoid "<phrase>"`. Ask the user whether to keep it.
4. If the user says yes, run `rules add --kind <kind> --text "<rule>" [--avoid "<phrase>"]`. If they say no, run `rules decline --kind <kind>`. Never add a rule the user has not approved.
5. Tell the user once that the rule now applies to future drafts. Use `rules list` to show active rules and `rules rm <N>` to remove one.

## After posting

When the user says they published a post, offer to record what they actually published, because that is the most useful lesson:

- If they paste the final text, run `posted <draft_id> --final -` with that text on stdin, or `posted <draft_id> --final <file>` for a file.
- After importing new posts, run `posted --auto`. It lists matches as `DRAFT_ID:POST_ID`. Show each match and ask the user to confirm it is the post they wrote from that draft. For each confirmed match, run `posted --accept DRAFT_ID:POST_ID`.

## Card

Run `stats` if it is stale. Read the `Top words` line of its output and show those words to the user. Ask which ones they are happy to share. Then run `card --words "<approved,words>"`. If they approve none, run `card` with no `--words`. The card is written to `share/card.html` in the store. Tell the user the path. Nothing is uploaded.

## Quiz

Pick three confirmed posts for the user, using IDs from `posts list --status confirmed`. Never use pending or rejected posts, because a rejected post may be AI-written. Write a fresh draft on a similar topic and save it with `draft save --platform <p>`. Then run `quiz --real <id1,id2,id3> --generated <draft_id>`. The quiz is written to `share/quiz.html` in the store. Tell the user the path, and that they can send it to friends.

## Writing rules

- Never invent people, numbers, dates, places or events. Use `[confirm: ...]` for anything missing.
- Write only in English. Skip any other language.
- Keep the user's facts and opinions. Change only the wording and the rhythm.
- Keep the platform conventions in `modes/posts.md`, including its Chat section; the voice comes from `profile.md`.

## Install

Users install this skill with `npx skills add justhashim/doppelpen`, or as a Claude Code plugin with `/plugin marketplace add justhashim/doppelpen`. Then they run `/doppelpen setup`.
