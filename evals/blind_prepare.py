"""Build a blind A/B test: one of each pair is a real post, the other a generated draft.

    python3 evals/blind_prepare.py --heldout DIR --generated DIR --out FILE [--seed N]

Writes FILE with the answer key ([{"pair", "a", "b", "answer"}]) and a sibling
FILE.sheet.json without answers, which is what the judge sees.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "skills" / "soundslikeme" / "scripts"))

from soundslikeme.errors import UserError
from soundslikeme.store import atomic_write


def load_real(directory: Path) -> List[str]:
    """One post per .md or .txt file in directory, in name order."""
    directory = Path(directory)
    if not directory.is_dir():
        raise UserError("no such folder: %s" % directory)
    files = sorted(f for f in directory.iterdir() if f.is_file() and f.suffix in (".md", ".txt"))
    posts: List[str] = []
    for f in files:
        try:
            posts.append(f.read_text(encoding="utf-8").strip())
        except (OSError, UnicodeDecodeError) as exc:
            raise UserError("cannot read %s as UTF-8 text: %s" % (f.name, exc))
    return posts


def build(heldout: Path, generated: Path, seed: int) -> List[Dict[str, Any]]:
    real = load_real(heldout)
    drafts = load_real(generated)
    if not real or not drafts:
        raise UserError("need at least one held-out post and one generated draft")
    rng = random.Random(seed)
    rng.shuffle(real)
    rng.shuffle(drafts)
    pairs: List[Dict[str, Any]] = []
    for number, (real_text, draft_text) in enumerate(zip(real, drafts), start=1):
        real_is_a = rng.random() < 0.5
        a, b = (real_text, draft_text) if real_is_a else (draft_text, real_text)
        pairs.append({"pair": number, "a": a, "b": b, "answer": "a" if real_is_a else "b"})
    return pairs


def sheet(pairs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    return [{"pair": p["pair"], "a": p["a"], "b": p["b"]} for p in pairs]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--heldout", required=True, type=Path, help="folder of held-out real posts")
    parser.add_argument("--generated", required=True, type=Path, help="folder of generated drafts")
    parser.add_argument("--out", required=True, type=Path, help="answer key JSON to write")
    parser.add_argument("--seed", type=int, default=0, help="shuffle seed (default 0)")
    args = parser.parse_args(argv)
    try:
        pairs = build(args.heldout, args.generated, args.seed)
    except UserError as exc:
        print("blind_prepare: %s" % exc, file=sys.stderr)
        return 1
    sheet_path = args.out.with_name(args.out.stem + ".sheet.json")
    atomic_write(args.out, json.dumps(pairs, indent=2, ensure_ascii=False) + "\n")
    atomic_write(sheet_path, json.dumps(sheet(pairs), indent=2, ensure_ascii=False) + "\n")
    print("wrote %d pair(s) to %s and the judge sheet to %s" % (len(pairs), args.out, sheet_path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
