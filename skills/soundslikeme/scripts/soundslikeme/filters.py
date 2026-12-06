"""Decide whether a typed chat message is the user's own English voice text, and strip what isn't."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import FrozenSet, Optional, Tuple

from .text import words

_STOPWORDS_PATH = Path(__file__).parent / "data" / "stopwords.txt"

_SYSTEM_REMINDER = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
_TASK_NOTIFICATION = re.compile(r"<task-notification>.*?</task-notification>", re.DOTALL)
_BASH_BLOCK = re.compile(r"<(bash-input|bash-stdout|bash-stderr)>.*?</\1>", re.DOTALL)
_ARTIFACT_OTHERS = "<artifact-content-authored-by-others"
# A message this long is almost always a pasted spec or generated prompt, not conversational voice.
MAX_WORDS = 600
# Claude Code writes <pasted_content id="2a5f">...</pasted_content id="2a5f"> (the closing tag can
# carry the id too; an opening tag may carry an ellipsis). An unclosed block runs to the end.
_PASTED = re.compile(r"<pasted_content[^>]*>.*?(?:</pasted_content[^>]*>|\Z)", re.DOTALL)
_COMMAND_MARKERS = ("<command-name>", "<local-command-stdout>", "[Request interrupted")
_FENCED = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_TRACE_LINE = re.compile(
    r"^[ \t]*(?:Traceback \(most recent call last\):?|File \".*\".*|.*\bat .*\([^)]*:\d+(?::\d+)?\))[ \t]*$",
    re.MULTILINE,
)
_PATH = re.compile(r"(?<![\w:/])(?:~|\.{1,2})?/[\w.\-]+(?:/[\w.\-]+)+|(?<![\w])[A-Za-z]:\\\S+")
_LETTER = re.compile(r"[^\W\d_]")


@lru_cache(maxsize=1)
def stopwords() -> FrozenSet[str]:
    """English function words from data/stopwords.txt. Shared by filters and stats."""
    lines = _STOPWORDS_PATH.read_text(encoding="utf-8").splitlines()
    return frozenset(
        line.strip().lower() for line in lines if line.strip() and not line.startswith("#")
    )


def is_english(text: str) -> bool:
    """True when there are at least 4 words, under 10% non-ASCII letters, and at least 15% stopwords."""
    ws = [w.lower() for w in words(text)]
    if len(ws) < 4:
        return False
    letters = _LETTER.findall(text)
    if letters:
        non_ascii = sum(1 for ch in letters if ord(ch) > 127)
        if non_ascii / len(letters) >= 0.10:
            return False
    stop = stopwords()
    hits = sum(1 for w in ws if w in stop)
    return hits / len(ws) >= 0.15


def _tidy(text: str) -> str:
    lines = (re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)


def clean(text: str) -> Tuple[Optional[str], str]:
    """Return (cleaned text, "ok") for voice text, or (None, reason) for anything skipped."""
    # Reminders are injected by the harness, not typed; they are not part of the ratio.
    if text.lstrip().startswith(_ARTIFACT_OTHERS):
        return None, "command"
    no_reminder = _SYSTEM_REMINDER.sub("", text)
    no_reminder = _TASK_NOTIFICATION.sub("", no_reminder)
    no_reminder = _BASH_BLOCK.sub("", no_reminder).strip()
    base_len = len(no_reminder)
    pasted_found = _PASTED.search(no_reminder) is not None
    stripped = _PASTED.sub("", no_reminder).strip()

    if stripped.startswith("/") or any(m in text for m in _COMMAND_MARKERS):
        return None, "command"

    body = _FENCED.sub("", stripped)
    body = _INLINE_CODE.sub("", body)
    body = _TRACE_LINE.sub("", body)
    body = _PATH.sub("", body)
    body = _tidy(body)

    if base_len and (base_len - len(body)) / base_len > 0.70:
        return None, "pasted" if pasted_found else "code"
    if len(words(body)) < 4:
        return None, "short"
    if len(words(body)) > MAX_WORDS:
        return None, "too_long"
    if not is_english(body):
        return None, "non_english"
    return body, "ok"
