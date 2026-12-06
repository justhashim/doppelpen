# Evals

Dev-only scripts that check whether soundslikeme works. None of this runs for users of the skill.

Nothing under `evals/private/` is committed. It holds your own posts, your store and your results.

## Discriminate: can `check` tell your posts from generic AI posts?

    python3 evals/discriminate.py --real evals/private/heldout --generic evals/data/generic_ai_posts.md

- `--real DIR`: one post per `.md` or `.txt` file.
- `--generic FILE`: posts separated by lines that contain only `---`. The shipped file has 10 synthetic posts written for this harness.
- Uses the stats and rules in `SOUNDSLIKEME_HOME` (default `~/.soundslikeme`). Run `setup` and `stats` first.

Each post gets the number of flags `check` raises, divided by its word count and scaled to flags per 100 words. Raw counts would mostly measure length. More flags per 100 words means more AI-like. The threshold is the midpoint of the two groups' mean rates.

## Blind test: can a generated draft pass as yours?

    python3 evals/blind_prepare.py --heldout DIR --generated DIR --out evals/private/pairs.json --seed 1
    # run the judge with evals/judge_prompt.md on evals/private/pairs.sheet.json, save its JSON
    python3 evals/blind_score.py --pairs evals/private/pairs.json --verdicts evals/private/verdicts.json

`blind_prepare` pairs each held-out real post with one generated draft and shuffles which side is A. The answer key goes to `--out`. The judge only sees `pairs.sheet.json`, which has no answers. `blind_score` prints `fooled: k/n`, the number of pairs where the judge picked the draft as the real post.

## Held-out data

Keep held-out posts out of the store. Use posts you wrote without AI help, and do not import them. Otherwise `check` and the judge both see text they are meant to test on.

## Tests

The eval scripts are covered by `tests/test_evals.py` and use synthetic data only.
