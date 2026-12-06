# Blind judge prompt

Used with `claude -p` for the blind test. Fill the two placeholders, then pipe the
result to Claude Code. The judge sees the user's voice profile and an answerless sheet,
never the answer key.

Placeholders:
- `{{PROFILE}}`: the contents of the store's `profile.md`, or `soundslikeme samples` output.
- `{{SHEET}}`: the contents of the `*.sheet.json` file written by `blind_prepare.py`.

---

You are judging short writing samples. For each pair below, exactly one of A or B was
written by the person described in the profile. The other was written by an AI tool that
was asked to imitate them. Pick the one you think the person wrote.

Judge from the writing itself: sentence length, punctuation habits, word choice, humour,
how the post opens and closes. Do not pick the longer or more polished one by default.
Do not explain at length.

## Writer profile

{{PROFILE}}

## Pairs

{{SHEET}}

## Output

Return only a JSON array, one object per pair, in the same order:

[{"pair": 1, "pick": "a"}, {"pair": 2, "pick": "b"}]

`pick` must be "a" or "b". No other text.
