"""Draft check: flag sentences that do not match the user's measured habits."""
from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .errors import UserError
from .importers import PLATFORMS
from .rules import active
from .stats import load_phrases
from .store import Store, read_json, read_stdin_text, read_text_file
from .text import split_sentences, words

MIN_PLATFORM_MESSAGES = 5
LENGTH_FACTOR = 1.5
LENGTH_FLOOR = 12
RARE_PER_1K = 0.5
MIN_HUMOR_POSTS = 3
HUMOR_OVER = "humor_over"
NO_EVIDENCE_NOTE = "Not enough of your writing yet to check habits. Import and confirm a few posts."
HASHTAG = re.compile(r"(?:^|(?<=[\s(\"'“]))#[A-Za-z]\w*")


@dataclass
class Flag:
    index: int
    sentence: str
    reason: str


def _tokens(text: str) -> List[str]:
    return [w.lower().replace("’", "'") for w in words(text)]


def _contains_phrase(text: str, phrase: str) -> bool:
    """Whole-word, case-insensitive match of phrase inside text."""
    haystack = " " + " ".join(_tokens(text)) + " "
    needle = " " + " ".join(_tokens(phrase)) + " "
    return bool(needle.strip()) and needle in haystack


def _reference(stats: Dict[str, Any], platform: str) -> Dict[str, Any]:
    block = stats.get("platforms", {}).get(platform)
    if block and block.get("messages", 0) >= MIN_PLATFORM_MESSAGES:
        return block
    return stats["chat"]


def _has_habit_evidence(stats: Dict[str, Any], platform: str) -> bool:
    return _reference(stats, platform).get("messages", 0) > 0


def _humor_summary(stats: Dict[str, Any], platform: str) -> Optional[Dict[str, Any]]:
    humor = stats.get("humor", {})
    return humor.get(platform) or humor.get("all")


def check(text: str, stats: Dict[str, Any], rules: List[Dict[str, Any]], platform: str,
          jokes: Optional[int] = None) -> List[Flag]:
    ref = _reference(stats, platform)
    habits = _has_habit_evidence(stats, platform)
    per_1k = ref.get("per_1k_words", {})
    p90 = ref.get("sentence_len", {}).get("p90", 0) if habits else 0
    never_used = set(ref.get("never_used", [])) if habits else set()
    phrases = [p for p in load_phrases() if p in never_used]
    flags: List[Flag] = []

    summary = _humor_summary(stats, platform)
    if (jokes is not None and summary is not None
            and summary.get("posts_annotated", 0) >= MIN_HUMOR_POSTS
            and jokes > summary.get("jokes_per_post_max", 0)):
        flags.append(Flag(index=-1, sentence="", reason=HUMOR_OVER))

    avoids = [(int(r["n"]), str(r["avoid"])) for r in rules if r.get("avoid")]
    rare_em_dash = habits and per_1k.get("em_dash", 0.0) < RARE_PER_1K
    rare_semicolon = habits and per_1k.get("semicolon", 0.0) < RARE_PER_1K

    for index, sentence in enumerate(split_sentences(text)):
        n_words = len(words(sentence))
        if platform != "chat" and p90 > 0 and n_words > LENGTH_FLOOR and n_words > LENGTH_FACTOR * p90:
            flags.append(Flag(index, sentence, "length"))
        if rare_em_dash and "—" in sentence:
            flags.append(Flag(index, sentence, "em_dash"))
        if rare_semicolon and ";" in sentence:
            flags.append(Flag(index, sentence, "semicolon"))
        for phrase in phrases:
            if _contains_phrase(sentence, phrase):
                flags.append(Flag(index, sentence, "ai_phrase:" + phrase))
        for number, avoid in avoids:
            if _contains_phrase(sentence, avoid):
                flags.append(Flag(index, sentence, "rule:%d" % number))
        if platform == "chat" and HASHTAG.search(sentence):
            flags.append(Flag(index, sentence, "hashtag"))
    return flags


def _cmd_check(args: Any) -> int:
    store = Store()
    store.require_init()
    stats = read_json(store.stats)
    if stats is None:
        raise UserError("no stats yet. Run: doppelpen stats")
    if args.file == "-":
        text = read_stdin_text()
    else:
        path = Path(args.file)
        if not path.is_file():
            raise UserError("no such file: %s" % args.file)
        text = read_text_file(path)
    flags = check(text, stats, active(store), args.platform, jokes=args.jokes)
    note = None if _has_habit_evidence(stats, args.platform) else NO_EVIDENCE_NOTE
    if args.json:
        data = {"flags": [asdict(flag) for flag in flags], "note": note}
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return 0
    if note:
        print(note)
    for flag in flags:
        if flag.index < 0:
            print("post: %s" % flag.reason)
        else:
            print("sentence %d: %s: %s" % (flag.index + 1, flag.reason, flag.sentence))
    if not flags and not note:
        print("No flags.")
    return 0


def _register_check(subparsers: Any) -> None:
    p = subparsers.add_parser("check", help="flag sentences in a draft that do not match your habits")
    p.add_argument("file", metavar="FILE", help="draft file, or - for stdin")
    p.add_argument("--platform", required=True, choices=PLATFORMS,
                   help="one of: " + ", ".join(PLATFORMS))
    p.add_argument("--jokes", type=int, default=None, help="number of jokes in the draft")
    p.add_argument("--json", action="store_true", help="print flags as JSON")
    p.set_defaults(func=_cmd_check)


def register(subparsers: Any) -> None:
    _register_check(subparsers)
