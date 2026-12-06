"""show: what was read, skipped, redacted, kept and learned. export: a paste-ready voice guide."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import corrections, rules, stats
from .errors import UserError
from .rules import END, START, _marker_span
from .store import Store, atomic_write, read_json, read_jsonl

NONE_YET = "none yet"
TRIMMED = "(profile trimmed)"
OMITTED = "(%d more rules omitted)"
RECENT_DRAFTS = 5
EXPORT_LIMIT = 4000
EXPORT_PHRASES = 10
ALWAYS_SKIPPED = ("too_long", "non_english")
POST_STATUSES = ("confirmed", "pending", "rejected")
EXPORT_HEADING = "# My writing voice"
EXPORT_INTRO = ("Use this guide when you write for me. It describes how I write, "
                "from my own words and measured habits.")


def _section(title: str, body: List[str]) -> List[str]:
    return ["## " + title, ""] + body + [""]


def _plural(n: int, word: str) -> str:
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def _read_lines(report: Dict[str, Any]) -> List[str]:
    sources = report.get("sources") or {}
    if not sources:
        return ["  " + NONE_YET]
    return ["  %s: %s, %s read, %s kept" % (name, _plural(int(counts.get("files", 0)), "file"),
                                             _plural(int(counts.get("read", 0)), "message"),
                                             counts.get("kept", 0))
            for name, counts in sources.items()]


def _skipped_lines(report: Dict[str, Any]) -> List[str]:
    skipped = dict(report.get("skipped") or {})
    for reason in ALWAYS_SKIPPED:
        skipped.setdefault(reason, 0)
    return ["  %s: %s" % (reason, n) for reason, n in sorted(skipped.items())]


def _redacted_lines(report: Dict[str, Any]) -> List[str]:
    redacted = report.get("redacted") or {}
    if not redacted:
        return ["  nothing"]
    return ["  %s: %s" % (kind, n) for kind, n in sorted(redacted.items())]


def _post_lines(store: Store) -> List[str]:
    counts: Dict[str, Counter] = {}
    for row in read_jsonl(store.posts):
        status = row.get("status") or "pending"
        counts.setdefault(str(row.get("platform") or "unknown"), Counter())[status] += 1
    if not counts:
        return ["  " + NONE_YET]
    lines = []
    for platform in sorted(counts):
        tally = counts[platform]
        lines.append("  %s: " % platform + ", ".join(
            "%s %d" % (status, tally.get(status, 0)) for status in POST_STATUSES))
    return lines


def _load_lines(store: Store) -> List[str]:
    chat = read_jsonl(store.prompts)
    confirmed = sum(1 for row in read_jsonl(store.posts) if row.get("status") == "confirmed")
    lines = [
        "  chat samples: %s (%s)" % (store.prompts, _plural(len(chat), "message")
                                     if store.prompts.exists() else NONE_YET),
        "  posts: %s (%s)" % (store.posts, "%d confirmed" % confirmed
                              if store.posts.exists() else NONE_YET),
        "  profile: %s (%s)" % (store.profile, "yes" if store.profile.exists() else NONE_YET),
        "  stats: %s (%s)" % (store.stats, "yes" if store.stats.exists() else NONE_YET),
        "  corrections: %s (%s)" % (store.corrections,
                                    "yes" if store.corrections.exists() else NONE_YET),
    ]
    return lines


def _fixes_lines(store: Store) -> List[str]:
    rows = corrections.fixes_per_post(store)
    if not rows:
        return ["  " + NONE_YET]
    recent = rows[-RECENT_DRAFTS:]
    average = sum(int(row["fixes"]) for row in recent) / len(recent)
    lines = ["  %s: %s" % (row["draft_id"], _plural(int(row["fixes"]), "fix")) for row in recent]
    lines.append("  average of last %d: %.1f" % (len(recent), average))
    return lines


def _rule_lines(store: Store) -> List[str]:
    active = rules.active(store)
    if not active:
        return ["  " + NONE_YET]
    lines = []
    for r in active:
        suffix = ' (avoid: "%s")' % r["avoid"] if r.get("avoid") else ""
        lines.append("  %d. [%s] %s%s" % (r["n"], r["kind"], r["text"], suffix))
    return lines


def show(store: Store) -> str:
    report = read_json(store.extraction_report, {}) or {}
    out: List[str] = []
    out += _section("What was read", _read_lines(report))
    out += _section("What was skipped", _skipped_lines(report))
    out += _section("What was redacted", _redacted_lines(report))
    out += _section("Your posts", _post_lines(store))
    out += _section("What the skill can load", _load_lines(store))
    out += _section("Fixes per post", _fixes_lines(store))
    out += _section("Learned rules", _rule_lines(store))
    return "\n".join(out).rstrip() + "\n"


def _profile_prose(store: Store) -> str:
    if not store.profile.exists():
        return ""
    text = store.profile.read_text(encoding="utf-8")
    try:
        span = _marker_span(text)
    except UserError:
        # Malformed markers: drop the marker strings only and keep everything else.
        return text.replace(START, "").replace(END, "").strip()
    if span is not None:
        # A balanced learned-rules block is rendered from the rules table below, not copied.
        text = text[:span[0]] + text[span[1]:]
    return text.strip()


def _fit(text: str, budget: int) -> str:
    """Shorten prose to at most `budget` characters, cutting at a word boundary."""
    if budget <= 0:
        return ""
    if len(text) <= budget:
        return text
    cut = text[:budget]
    match = re.search(r"\s\S*$", cut)
    if match:
        cut = cut[:match.start()]
    return cut.rstrip()


def _export_numbers(store: Store) -> List[str]:
    data = read_json(store.stats)
    if not data:
        return ["- " + NONE_YET]
    chat = data.get("chat") or {}
    sentence = chat.get("sentence_len") or {}
    per_1k = chat.get("per_1k_words") or {}
    slang = chat.get("slang") or {}
    never = list(chat.get("never_used") or [])
    lines = [
        "- Sentence length (words): p50 %s, p90 %s" % (sentence.get("p50", 0), sentence.get("p90", 0)),
        "- Per 1k words: em dash %s, semicolon %s, exclamation %s, question %s"
        % (per_1k.get("em_dash", 0), per_1k.get("semicolon", 0),
           per_1k.get("exclamation", 0), per_1k.get("question", 0)),
    ]
    used = ["%s %s" % (term, n) for term, n in slang.items() if n]
    lines.append("- Slang I use: " + (", ".join(used) if used else "none"))
    total = len(stats.load_phrases())
    shown = ", ".join('"%s"' % p for p in never[:EXPORT_PHRASES])
    lines.append("- AI-tell phrases I never use: %d of %d%s"
                 % (len(never), total, (" (for example " + shown + ")") if never else ""))
    humor = (data.get("humor") or {}).get("all") or {}
    annotated = int(humor.get("posts_annotated", 0))
    if annotated:
        lines.append("- Humour: about %s jokes per post, over %d annotated post(s)"
                     % (humor.get("jokes_per_post_mean", 0), annotated))
    else:
        lines.append("- Humour: no annotated posts yet")
    return lines


def _export_rules(store: Store) -> List[str]:
    lines = []
    for r in rules.active(store):
        suffix = ' Avoid: "%s".' % r["avoid"] if r.get("avoid") else ""
        lines.append("- %s%s" % (r["text"], suffix))
    return lines


def _whole_lines(items: List[str], avail: int) -> List[str]:
    """The leading items that fit in `avail` characters, each with its newline. Never cuts an item."""
    kept: List[str] = []
    used = 0
    for item in items:
        cost = len(item) + 1
        if used + cost > avail:
            break
        kept.append(item)
        used += cost
    return kept


def _render(title: str, body: List[str]) -> str:
    return "## %s\n\n%s\n\n" % (title, "\n".join(body))


def export(store: Store) -> str:
    """Rules are budgeted first and kept whole; the profile prose gets whatever room is left."""
    head = EXPORT_HEADING + "\n\n" + EXPORT_INTRO + "\n\n"
    numbers = _render("Numbers", _export_numbers(store))
    prose_head = "## About my writing\n\n"
    rules_head = "## Learned rules\n\n"
    rule_items = _export_rules(store)

    # Reserve room for the profile trim note, the omitted-rules note and the section breaks.
    reserved = (len(head) + len(numbers) + len(prose_head) + len(TRIMMED) + 4
                + len(rules_head) + 2)
    if rule_items:
        reserved += len(OMITTED % len(rule_items)) + 1
    kept = _whole_lines(rule_items, EXPORT_LIMIT - reserved)
    omitted = len(rule_items) - len(kept)
    if not rule_items:
        rule_body = ["- " + NONE_YET]
    else:
        rule_body = kept + ([OMITTED % omitted] if omitted else [])
    rules_section = _render("Learned rules", rule_body)

    prose_budget = (EXPORT_LIMIT - len(head) - len(numbers) - len(prose_head)
                    - len(rules_section) - 2)
    prose = _profile_prose(store)
    if not prose:
        body = NONE_YET
    elif len(prose) <= prose_budget:
        body = prose
    else:
        trimmed = _fit(prose, prose_budget - len(TRIMMED) - 2)
        body = trimmed + "\n\n" + TRIMMED if trimmed else TRIMMED
    text = head + prose_head + body + "\n\n" + numbers + rules_section
    return text.rstrip() + "\n"


def _cmd_show(args: Any) -> int:
    store = Store()
    store.require_init()
    print(show(store), end="")
    return 0


def _cmd_export(args: Any) -> int:
    store = Store()
    store.require_init()
    text = export(store)
    if args.out:
        target = Path(args.out).expanduser()
        if target.is_dir():
            raise UserError("%s is a folder; give a file name for --out" % args.out)
        atomic_write(target, text)
        print("Wrote %s" % target)
        return 0
    print(text, end="")
    return 0


def register_show(subparsers: Any) -> None:
    p = subparsers.add_parser("show", help="what was read, skipped, redacted and learned")
    p.set_defaults(func=_cmd_show)


def register_export(subparsers: Any) -> None:
    p = subparsers.add_parser("export", help="print a paste-ready voice guide for other AI tools")
    p.add_argument("--out", metavar="FILE", default=None, help="write the guide to FILE instead")
    p.set_defaults(func=_cmd_export)
