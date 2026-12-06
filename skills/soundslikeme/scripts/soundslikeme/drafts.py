"""Drafts: the text the agent wrote for the user. `<id>.md` may be edited, `<id>.orig.md` never is."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .store import Store, _atomic_write, append_jsonl, read_jsonl, write_jsonl


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def save(store: Store, text: str, platform: str, now: Optional[datetime] = None) -> str:
    moment = (now or utcnow()).astimezone(timezone.utc)
    stamp = moment.strftime("%Y%m%d-%H%M%S")
    for _ in range(20):
        draft_id = "%s-%s" % (stamp, secrets.token_hex(2))
        if not (store.drafts_dir / (draft_id + ".orig.md")).exists():
            break
    else:
        raise RuntimeError("could not find a free draft id")
    _atomic_write(store.drafts_dir / (draft_id + ".md"), text)
    _atomic_write(store.drafts_dir / (draft_id + ".orig.md"), text)
    append_jsonl(store.drafts_index, {
        "id": draft_id,
        "platform": platform,
        "created": moment.strftime("%Y-%m-%dT%H:%M:%SZ"),
    })
    return draft_id


def index(store: Store) -> List[Dict[str, str]]:
    return read_jsonl(store.drafts_index)


def get(store: Store, draft_id: str) -> Optional[Dict[str, str]]:
    for row in index(store):
        if row.get("id") == draft_id:
            return row
    return None


def read_original(store: Store, draft_id: str) -> str:
    return (store.drafts_dir / (draft_id + ".orig.md")).read_text(encoding="utf-8")


def read_current(store: Store, draft_id: str) -> str:
    return (store.drafts_dir / (draft_id + ".md")).read_text(encoding="utf-8")


def mark_posted(store: Store, draft_id: str, post_id: Optional[str] = None) -> None:
    """Record on the draft's index entry that it was published (and as which post, if known)."""
    rows = index(store)
    for row in rows:
        if row.get("id") == draft_id:
            if post_id:
                row["posted_post_id"] = post_id
            else:
                row["posted"] = True
    write_jsonl(store.drafts_index, rows)
