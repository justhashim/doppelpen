# Changelog

All notable changes to this project are documented in this file. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

- Add a chat platform for casual group messages.
- Tests no longer create ~/.doppelpen in the real home folder.
- Renamed from soundslikeme to doppelpen.

## [0.1.0] - 2026-12-06

- Learns your writing voice from your chat history in Claude Code, Codex, Gemini CLI and Cursor (where available). Only English messages you wrote are kept, and secrets, emails, phone numbers and tokens in URLs are redacted.
- Imports your posts from a Medium export or profile, LinkedIn and X archives, files, or pasted text. You confirm each post before it counts toward your voice.
- Measures sentence length, punctuation, words you use and never use, and how you open and close posts.
- Drafts and rewrites posts in your voice, and `check` flags sentences that do not match your habits.
- Records the sentences you change in drafts and in the version you publish. Repeated fixes become rules you approve or decline.
- Tracks how often you joke in confirmed posts, and flags drafts that go over your usual rate.
- Exports a paste-ready voice guide for other AI tools, and makes a shareable voice card and a "which one is mine?" quiz.
- `posts list [--status confirmed]` lists your posts with IDs and redacted previews.
- `check` prints "No flags." when a draft has none.
- Stats and the voice card say when a humour figure comes from fewer than 3 posts.
- The skill sizes jokes by jokes per 100 words, falling back to your all-platform rate.
- Installs with `npx skills add`, the Claude Code plugin marketplace, or `install.sh`. Nothing is uploaded.
