"""Authorship check for imported posts. Only posts the user confirmed are ever used."""
from __future__ import annotations

from dataclasses import asdict, fields
from typing import Any, Dict, List, Optional

from .errors import UserError
from .importers import Post
from .store import Store, read_jsonl, write_jsonl

PENDING = "pending"
CONFIRMED = "confirmed"
REJECTED = "rejected"
_DECISIONS = (CONFIRMED, REJECTED)
_POST_FIELDS = tuple(f.name for f in fields(Post))


def _to_post(row: Dict[str, Any]) -> Post:
    return Post(**{name: row.get(name) for name in _POST_FIELDS})


def add_pending(store: Store, posts: List[Post]) -> int:
    """Store posts as pending. IDs already on file (in any status) are skipped."""
    rows = read_jsonl(store.posts)
    seen = {row.get("id") for row in rows}
    new_rows: List[Dict[str, Any]] = []
    for post in posts:
        if post.id in seen:
            continue
        seen.add(post.id)
        row = asdict(post)
        row["status"] = PENDING
        new_rows.append(row)
    if new_rows:
        write_jsonl(store.posts, rows + new_rows)
    return len(new_rows)


def page(store: Store, n: int, size: int = 20) -> List[Dict[str, Any]]:
    """Page n (1-based) of pending posts, newest first."""
    if n < 1:
        raise UserError("--page must be at least 1")
    pending = [row for row in read_jsonl(store.posts) if row.get("status") == PENDING]
    pending.sort(key=lambda row: str(row.get("date") or ""), reverse=True)
    return pending[(n - 1) * size: n * size]


def set_status(store: Store, ids: List[str], status: str) -> None:
    if status not in _DECISIONS:
        raise UserError("status must be confirmed or rejected")
    rows = read_jsonl(store.posts)
    by_id = {row.get("id"): row for row in rows}
    missing = [pid for pid in ids if pid not in by_id]
    if missing:
        raise UserError("no imported post with id: " + ", ".join(missing))
    for pid in ids:
        by_id[pid]["status"] = status
    write_jsonl(store.posts, rows)


def confirmed(store: Store, platform: Optional[str] = None) -> List[Post]:
    return [
        _to_post(row)
        for row in read_jsonl(store.posts)
        if row.get("status") == CONFIRMED and (platform is None or row.get("platform") == platform)
    ]
