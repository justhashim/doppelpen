from __future__ import annotations

from pathlib import Path
from typing import Iterator

from ._common import Message, as_str, iter_json_lines

NAME = "codex"

_INJECTED_PREFIXES = ("<environment_context>", "<user_instructions>")


def find(user_home: Path) -> list:
    return sorted(Path(user_home).glob(".codex/sessions/**/rollout-*.jsonl"))


def read(path: Path) -> Iterator[Message]:
    # Only event_msg/user_message: response_item user records duplicate these.
    session = Path(path).stem
    for rec in iter_json_lines(path):
        if rec.get("type") != "event_msg":
            continue
        payload = rec.get("payload")
        if not isinstance(payload, dict) or payload.get("type") != "user_message":
            continue
        text = payload.get("message")
        if not isinstance(text, str) or not text.strip():
            continue
        if text.lstrip().startswith(_INJECTED_PREFIXES):
            continue
        yield Message(NAME, text, as_str(rec.get("timestamp")), session)
