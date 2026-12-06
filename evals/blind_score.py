"""Score a blind A/B test. A pair counts as fooled when the judge picked the generated post as real.

    python3 evals/blind_score.py --pairs FILE --verdicts FILE

VERDICTS is JSON: [{"pair": 1, "pick": "a"}, ...], one entry per pair, pick "a" or "b".
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "skills" / "soundslikeme" / "scripts"))

from soundslikeme.errors import UserError


def score(pairs: List[Dict[str, Any]], verdicts: List[Dict[str, Any]]) -> Tuple[int, int]:
    picks: Dict[Any, str] = {}
    for verdict in verdicts:
        pick = verdict.get("pick")
        if pick not in ("a", "b"):
            raise UserError("pair %s: pick must be a or b" % verdict.get("pair"))
        picks[verdict.get("pair")] = pick
    fooled = 0
    for pair in pairs:
        if pair["pair"] not in picks:
            raise UserError("no verdict for pair %s" % pair["pair"])
        if picks[pair["pair"]] != pair["answer"]:
            fooled += 1
    return fooled, len(pairs)


def _load(path: Path) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise UserError("cannot read %s: %s" % (path, exc))


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--pairs", required=True, type=Path, help="answer key from blind_prepare")
    parser.add_argument("--verdicts", required=True, type=Path, help="judge picks, JSON")
    args = parser.parse_args(argv)
    try:
        fooled, total = score(_load(args.pairs), _load(args.verdicts))
    except UserError as exc:
        print("blind_score: %s" % exc, file=sys.stderr)
        return 1
    print("fooled: %d/%d" % (fooled, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
