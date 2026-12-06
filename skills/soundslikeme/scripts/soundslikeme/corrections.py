"""Corrections: before/after sentence pairs from the user's fixes, and the fixes-per-post metric."""
from __future__ import annotations

import difflib
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from . import drafts, posts
from .store import Store, append_jsonl, read_jsonl
from .text import normalize, split_sentences

ORIGINS = ("chat", "file", "posted")


def _parse_date(value: Any) -> Optional[date]:
    """Read an ISO date or datetime string. None when it can't be read."""
    if not value:
        return None
    raw = str(value).strip()
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00")).date()
    except ValueError:
        pass
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        return None


def diff(original: str, final: str) -> List[Tuple[str, str]]:
    a, b = split_sentences(original), split_sentences(final)
    pairs: List[Tuple[str, str]] = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "replace":
            old, new = a[i1:i2], b[j1:j2]
            for k in range(max(len(old), len(new))):
                pairs.append((old[k] if k < len(old) else "", new[k] if k < len(new) else ""))
        elif tag == "delete":
            pairs.extend((s, "") for s in a[i1:i2])
        elif tag == "insert":
            pairs.extend(("", s) for s in b[j1:j2])
    return pairs


def add(store: Store, draft_id: str, before: str, after: str, note: str = "", kind: str = "",
        origin: str = "chat", post_id: Optional[str] = None,
        now: Optional[datetime] = None) -> Dict[str, Any]:
    """Store one correction. A (draft_id, before, after) triple already on file is returned, not duplicated."""
    if origin not in ORIGINS:
        raise ValueError("origin must be one of: " + ", ".join(ORIGINS))
    if drafts.get(store, draft_id) is None:
        raise ValueError("no draft with id %s" % draft_id)
    for row in read_jsonl(store.corrections):
        if row.get("draft_id") == draft_id and row.get("before") == before and row.get("after") == after:
            return row
    moment = (now or drafts.utcnow()).astimezone(timezone.utc)
    row: Dict[str, Any] = {
        "draft_id": draft_id, "before": before, "after": after, "note": note, "kind": kind,
        "origin": origin, "created": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if post_id:
        row["post_id"] = post_id
    append_jsonl(store.corrections, row)
    return row


def learn(store: Store, draft_id: str, final: Optional[str] = None, origin: str = "file",
          post_id: Optional[str] = None, now: Optional[datetime] = None) -> int:
    """Record every sentence the final text changed from the original. Returns pairs newly stored."""
    if drafts.get(store, draft_id) is None:
        raise ValueError("no draft with id %s" % draft_id)
    if final is None:
        final = drafts.read_current(store, draft_id)
    existing = len(read_jsonl(store.corrections))
    for before, after in diff(drafts.read_original(store, draft_id), final):
        add(store, draft_id, before, after, origin=origin, post_id=post_id, now=now)
    count = len(read_jsonl(store.corrections)) - existing
    return count


def match_posted(store: Store, max_days: int = 14, min_ratio: float = 0.5) -> List[Dict[str, Any]]:
    learned = {row.get("draft_id") for row in read_jsonl(store.corrections) if row.get("post_id")}
    learned |= {row.get("id") for row in drafts.index(store) if row.get("posted_post_id") or row.get("posted")}
    candidates = [p for p in posts.confirmed(store) if _parse_date(p.date) is not None]
    found: List[Dict[str, Any]] = []
    for draft in drafts.index(store):
        draft_id = str(draft.get("id"))
        created = _parse_date(draft.get("created"))
        if draft_id in learned or created is None:
            continue
        try:
            texts = [drafts.read_original(store, draft_id), drafts.read_current(store, draft_id)]
        except OSError:
            continue
        best: Optional[Dict[str, Any]] = None
        for post in candidates:
            when = _parse_date(post.date)
            if post.platform != draft.get("platform") or when is None:
                continue
            if not created <= when <= created + timedelta(days=max_days):
                continue
            ratio = max(difflib.SequenceMatcher(None, normalize(t), normalize(post.text)).ratio()
                        for t in texts)
            if ratio >= min_ratio and (best is None or ratio > best["ratio"]):
                best = {"draft_id": draft_id, "post_id": post.id, "ratio": ratio}
        if best is not None:
            found.append(best)
    return found


def fixes_per_post(store: Store) -> List[Dict[str, Any]]:
    fixed: Dict[str, set] = {}
    for row in read_jsonl(store.corrections):
        if row.get("before"):
            fixed.setdefault(str(row.get("draft_id")), set()).add(row["before"])
    return [{"draft_id": d["id"], "fixes": len(fixed.get(d["id"], ()))} for d in drafts.index(store)]
