"""Learned rules: propose a rule when the same kind of correction recurs, then keep active rules in profile.md."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .errors import UserError
from .store import Store, atomic_write, append_jsonl, read_jsonl, write_jsonl

START = "<!-- soundslikeme:learned-rules:start -->"
END = "<!-- soundslikeme:learned-rules:end -->"
EXAMPLES = 3


def _rows(store: Store) -> List[Dict[str, Any]]:
    return read_jsonl(store.rules)


def _kind_rows(store: Store, kind: str) -> List[Dict[str, Any]]:
    return [r for r in _rows(store) if r.get("kind") == kind]


def _kind_sources(store: Store, kind: str) -> List[int]:
    return [i for i, r in enumerate(read_jsonl(store.corrections)) if r.get("kind") == kind]


def _next_n(rows: List[Dict[str, Any]]) -> int:
    return max([int(r.get("n", 0)) for r in rows] + [0]) + 1


def pending(store: Store, threshold: int = 2) -> List[Dict[str, Any]]:
    """Kinds with at least `threshold` corrections and no rule or decision row yet."""
    decided = {r.get("kind") for r in _rows(store)}
    by_kind: Dict[str, List[Dict[str, Any]]] = {}
    for row in read_jsonl(store.corrections):
        kind = row.get("kind")
        if kind:
            by_kind.setdefault(kind, []).append(row)
    found: List[Dict[str, Any]] = []
    for kind, items in by_kind.items():
        if kind in decided or len(items) < threshold:
            continue
        examples = [{"before": r.get("before", ""), "after": r.get("after", ""), "note": r.get("note", "")}
                    for r in items[:EXAMPLES]]
        found.append({"kind": kind, "count": len(items), "examples": examples})
    return found


def _read_profile(store: Store) -> str:
    return store.profile.read_text(encoding="utf-8") if store.profile.exists() else ""


def _marker_span(text: str) -> Optional[Tuple[int, int]]:
    """Span of the learned-rules block: None when absent, refused when the markers are malformed."""
    starts, ends = text.count(START), text.count(END)
    if starts == 0 and ends == 0:
        return None
    if starts == 1 and ends == 1 and text.find(START) < text.find(END):
        return text.find(START), text.find(END) + len(END)
    raise UserError("profile.md has malformed learned-rules markers; repair or remove the stray "
                    "marker in profile.md, then retry")


def add(store: Store, kind: str, text: str, avoid: Optional[str] = None) -> Dict[str, Any]:
    kind, text = kind.strip(), text.strip()
    if not kind:
        raise UserError("a rule needs a kind")
    if not text:
        raise UserError("a rule needs text")
    if _kind_rows(store, kind):
        raise UserError("kind %r already has a rule or a decision" % kind)
    rows = _rows(store)
    row: Dict[str, Any] = {
        "n": _next_n(rows), "kind": kind, "text": text, "avoid": avoid or None,
        "sources": _kind_sources(store, kind), "status": "active",
    }
    _marker_span(_read_profile(store))  # refuse before writing anything
    append_jsonl(store.rules, row)
    render_profile_block(store)
    return row


def decline(store: Store, kind: str) -> None:
    kind = kind.strip()
    if not kind:
        raise UserError("declining needs a kind")
    if _kind_rows(store, kind):
        raise UserError("kind %r already has a rule or a decision" % kind)
    rows = _rows(store)
    append_jsonl(store.rules, {
        "n": _next_n(rows), "kind": kind, "text": "", "avoid": None,
        "sources": _kind_sources(store, kind), "status": "declined",
    })


def remove(store: Store, n: int) -> None:
    rows = _rows(store)
    target = next((r for r in rows if r.get("n") == n and r.get("status") == "active"), None)
    if target is None:
        raise UserError("no active rule number %d" % n)
    _marker_span(_read_profile(store))  # refuse before writing anything
    target["status"] = "removed"
    write_jsonl(store.rules, rows)
    render_profile_block(store)


def active(store: Store) -> List[Dict[str, Any]]:
    return [r for r in _rows(store) if r.get("status") == "active"]


def _block(store: Store) -> str:
    lines = [START, "## Learned rules"]
    for r in active(store):
        line = "%d. %s" % (r["n"], r["text"])
        if r.get("avoid"):
            line += ' Avoid: "%s".' % r["avoid"]
        lines.append(line)
    lines.append(END)
    return "\n".join(lines)


def render_profile_block(store: Store) -> None:
    """Rewrite the learned-rules block in profile.md, leaving the text around it untouched."""
    block = _block(store)
    text = _read_profile(store)
    span = _marker_span(text)
    if span is not None:
        new = text[:span[0]] + block + text[span[1]:]
    else:
        if text:
            if not text.endswith("\n"):
                text += "\n"
            text += "\n"
        new = text + block + "\n"
    atomic_write(store.profile, new)
