"""Measure how well `soundslikeme check` tells your posts from generic AI posts.

More flags means more AI-like. The threshold is the midpoint of the two group
means; a post with more flags than the threshold is called generic.

    python3 evals/discriminate.py --real DIR --generic FILE [--platform linkedin]

DIR holds one post per .md or .txt file. FILE holds posts separated by lines
that contain only `---`. Uses the stats and rules of the store in
SOUNDSLIKEME_HOME (default ~/.soundslikeme).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "skills" / "soundslikeme" / "scripts"))

from soundslikeme.check import check
from soundslikeme.errors import UserError
from soundslikeme.rules import active
from soundslikeme.store import Store, read_json
from soundslikeme.text import words

SEPARATOR = "---"


def load_real(directory: Path) -> List[str]:
    directory = Path(directory)
    if not directory.is_dir():
        raise UserError("no such folder: %s" % directory)
    files = sorted(p for p in directory.iterdir() if p.is_file() and p.suffix in (".md", ".txt"))
    posts: List[str] = []
    for p in files:
        try:
            posts.append(p.read_text(encoding="utf-8").strip())
        except (OSError, UnicodeDecodeError) as exc:
            raise UserError("cannot read %s as UTF-8 text: %s" % (p.name, exc))
    return posts


def load_generic(path: Path) -> List[str]:
    path = Path(path)
    if not path.is_file():
        raise UserError("no such file: %s" % path)
    posts: List[str] = []
    block: List[str] = []
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise UserError("cannot read %s as UTF-8 text: %s" % (path.name, exc))
    for line in text.split("\n"):
        if line.strip() == SEPARATOR:
            posts.append("\n".join(block).strip())
            block = []
        else:
            block.append(line)
    posts.append("\n".join(block).strip())
    return [post for post in posts if post]


def _rate(text: str, stats: Dict[str, Any], rules: List[Dict[str, Any]], platform: str) -> float:
    """Flags per 100 words, so a long post is not penalised for its length."""
    n_words = len(words(text))
    if n_words == 0:
        return 0.0
    return 100.0 * len(check(text, stats, rules, platform)) / n_words


def evaluate(real: List[str], generic: List[str], stats: Dict[str, Any],
             rules: List[Dict[str, Any]], platform: str) -> Dict[str, Any]:
    if not real or not generic:
        raise UserError("need at least one real post and one generic post")
    real_rates = [_rate(text, stats, rules, platform) for text in real]
    generic_rates = [_rate(text, stats, rules, platform) for text in generic]
    real_mean = sum(real_rates) / len(real_rates)
    generic_mean = sum(generic_rates) / len(generic_rates)
    threshold = (real_mean + generic_mean) / 2
    real_correct = sum(1 for r in real_rates if r <= threshold)
    generic_correct = sum(1 for r in generic_rates if r > threshold)
    total = len(real_rates) + len(generic_rates)
    return {
        "real_total": len(real_rates),
        "generic_total": len(generic_rates),
        "real_mean": real_mean,
        "generic_mean": generic_mean,
        "threshold": threshold,
        "real_correct": real_correct,
        "generic_correct": generic_correct,
        "accuracy": (real_correct + generic_correct) / total,
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--real", required=True, type=Path, help="folder of your own posts")
    parser.add_argument("--generic", required=True, type=Path, help="file of generic posts, split by ---")
    parser.add_argument("--platform", default="linkedin", help="platform block to check against")
    args = parser.parse_args(argv)
    try:
        store = Store()
        stats = read_json(store.stats)
        if stats is None:
            raise UserError("no stats yet. Run: soundslikeme stats")
        result = evaluate(load_real(args.real), load_generic(args.generic), stats,
                          active(store), args.platform)
    except UserError as exc:
        print("discriminate: %s" % exc, file=sys.stderr)
        return 1
    print("real posts: %d, mean flags per 100 words %.2f" % (result["real_total"], result["real_mean"]))
    print("generic posts: %d, mean flags per 100 words %.2f" % (result["generic_total"], result["generic_mean"]))
    print("threshold: %.2f flags per 100 words" % result["threshold"])
    print("real correctly called real: %d/%d" % (result["real_correct"], result["real_total"]))
    print("generic correctly called generic: %d/%d" % (result["generic_correct"], result["generic_total"]))
    print("accuracy: %.1f%%" % (100 * result["accuracy"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
