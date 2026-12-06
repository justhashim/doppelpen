from __future__ import annotations

import re
from pathlib import Path
from typing import Iterator, List

from ._common import Message, as_str, iter_json_lines

NAME = "codex"

_INJECTED_PREFIXES = ("<environment_context>", "<user_instructions>", "<permissions",
                      "<INSTRUCTIONS>", "# AGENTS.md instructions")
_TAGGED_BLOCK = re.compile(r"<([A-Za-z_][\w.-]*)[\s>].*</\1>\Z", re.DOTALL)


def find(user_home: Path) -> list:
    return sorted(Path(user_home).glob(".codex/sessions/**/rollout-*.jsonl"))


def _is_injected(text: str) -> bool:
    stripped = text.strip()
    if stripped.startswith(_INJECTED_PREFIXES):
        return True
    match = _TAGGED_BLOCK.match(stripped)
    if not match:
        return False
    # A single block: the opening tag must not recur ("<code>a</code> and <code>b</code>").
    tag = match.group(1)
    return len(re.findall(r"<%s[\s>]" % re.escape(tag), stripped)) == 1


def _response_text(payload: dict) -> str:
    content = payload.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "\n".join(b["text"] for b in content
                     if isinstance(b, dict) and b.get("type") == "input_text"
                     and isinstance(b.get("text"), str))


def read(path: Path) -> Iterator[Message]:
    """Older logs carry event_msg/user_message; newer ones only response_item
    user messages. Per file, use event_msg if any exists, else response_item.
    Single pass: event_msg texts are yielded immediately; only response_item
    user messages of this one (per-session, small) file are buffered."""
    session = Path(path).stem
    buffered: List[Message] = []
    saw_event = False
    for rec in iter_json_lines(path):
        payload = rec.get("payload")
        if not isinstance(payload, dict):
            continue
        kind = rec.get("type")
        if kind == "event_msg" and payload.get("type") == "user_message":
            saw_event = True
            text = payload.get("message")
        elif (kind == "response_item" and payload.get("type") == "message"
              and payload.get("role") == "user" and not saw_event):
            text = _response_text(payload)
        else:
            continue
        if not isinstance(text, str) or not text.strip() or _is_injected(text):
            continue
        msg = Message(NAME, text, as_str(rec.get("timestamp")), session)
        if kind == "event_msg":
            yield msg
        else:
            buffered.append(msg)
    if not saw_event:
        yield from buffered
