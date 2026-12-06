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


def _check_rows(rows: Any, name: str, keys: Tuple[str, ...]) -> List[Dict[str, Any]]:
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise UserError("%s must be a JSON list of objects" % name)
    for row in rows:
        missing = [key for key in keys if key not in row]
        if missing:
            raise UserError("%s entry is missing %s" % (name, ", ".join(missing)))
    return rows


def score(pairs: Any, verdicts: Any) -> Tuple[int, int]:
    pairs = _check_rows(pairs, "pairs file", ("pair", "answer"))
    verdicts = _check_rows(verdicts, "verdicts file", ("pair", "pick"))
    picks: Dict[Any, str] = {}
    for verdict in verdicts:
        if verdict["pick"] not in ("a", "b"):
            raise UserError("pair %s: pick must be a or b" % verdict["pair"])
        picks[verdict["pair"]] = verdict["pick"]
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
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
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
