from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterator, List

from ._common import Message, as_str

NAME = "gemini"

# Path globs and record shapes (logs.json "message" string; chats/*.json "content"
# string or list of {"text"} parts) cross-checked against shibu0x/parrot
# scripts/extract.py (MIT), https://github.com/shibu0x/parrot.


def find(user_home: Path) -> list:
    base = Path(user_home) / ".gemini" / "tmp"
    return sorted(base.glob("*/logs.json")) + sorted(base.glob("*/chats/*.json"))


def _load(path: Path) -> Any:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return json.load(handle)
    except (OSError, ValueError, RecursionError):
        return None


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p if isinstance(p, str) else p["text"] for p in content
                         if isinstance(p, str) or (isinstance(p, dict) and isinstance(p.get("text"), str)))
    return ""


def _records(data: Any) -> List[dict]:
    """logs.json is a JSON array of entries; a chat file is an object with a
    "messages" array. Anything else yields nothing."""
    if isinstance(data, dict):
        data = data.get("messages")
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def read(path: Path) -> Iterator[Message]:
    """Whole-file JSON (not JSONL); a corrupt or unexpected file yields nothing."""
    data = _load(path)
    default_session = as_str(data.get("sessionId")) if isinstance(data, dict) else None
    for rec in _records(data):
        if rec.get("type") != "user":
            continue
        text = _content_text(rec["message"] if "message" in rec else rec.get("content"))
        if not text.strip():
            continue
        yield Message(NAME, text, as_str(rec.get("timestamp")),
                      as_str(rec.get("sessionId")) or default_session or Path(path).parent.name)
