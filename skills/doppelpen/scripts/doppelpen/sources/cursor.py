from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Iterator

from ._common import Message, as_str

NAME = "cursor"

_DB_PATHS = (
    Path(".config/Cursor/User/globalStorage/state.vscdb"),                          # Linux
    Path("Library/Application Support/Cursor/User/globalStorage/state.vscdb"),      # macOS
)

# Community-documented (no official schema): chat messages are rows
# "bubbleId:<chat>:<bubble>" in table cursorDiskKV, JSON values with
# type 1 = user, 2 = assistant, and the prose in "text".


def find(user_home: Path) -> list:
    return [Path(user_home) / p for p in _DB_PATHS if (Path(user_home) / p).is_file()]


def read(path: Path) -> Iterator[Message]:
    """Read-only; a missing/locked DB or missing table yields nothing."""
    try:
        conn = sqlite3.connect("file:%s?mode=ro" % Path(path).resolve().as_posix().replace("?", "%3f"),
                               uri=True, timeout=1)
    except sqlite3.Error:
        return
    try:
        rows = conn.execute("SELECT key, value FROM cursorDiskKV WHERE key LIKE 'bubbleId:%'")
        for key, value in rows:
            try:
                rec = json.loads(value)
            except (TypeError, ValueError, RecursionError):
                continue
            if not isinstance(rec, dict) or rec.get("type") != 1:
                continue
            text = rec.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            ts = rec.get("createdAt")
            parts = str(key).split(":")
            yield Message(NAME, text, ts if isinstance(ts, str) else (str(ts) if isinstance(ts, (int, float)) else None),
                          parts[1] if len(parts) > 1 else "")
    except sqlite3.Error:
        return
    finally:
        conn.close()
