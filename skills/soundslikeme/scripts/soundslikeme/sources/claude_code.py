from __future__ import annotations

import os
from pathlib import Path
from typing import Iterator

from ._common import Message, as_str, iter_json_lines

NAME = "claude_code"


def find(user_home: Path) -> list:
    config = os.environ.get("CLAUDE_CONFIG_DIR")
    base = Path(config).expanduser() if config else Path(user_home) / ".claude"
    return sorted((base / "projects").glob("*/*.jsonl"))


def _typed_text(content) -> str:
    """Text the human typed, or "" when the record is not plain typed input."""
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts = []
    for block in content:
        if not isinstance(block, dict) or block.get("type") == "tool_result":
            return ""
        if block.get("type") == "text" and isinstance(block.get("text"), str):
            parts.append(block["text"])
    return "\n".join(parts)


def read(path: Path) -> Iterator[Message]:
    for rec in iter_json_lines(path):
        if (rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain")
                or rec.get("isCompactSummary") or rec.get("isVisibleInTranscriptOnly")):
            continue
        message = rec.get("message")
        if not isinstance(message, dict) or message.get("role") != "user":
            continue
        text = _typed_text(message.get("content"))
        if not text.strip():
            continue
        yield Message(NAME, text, as_str(rec.get("timestamp")),
                      as_str(rec.get("sessionId")) or Path(path).stem)
