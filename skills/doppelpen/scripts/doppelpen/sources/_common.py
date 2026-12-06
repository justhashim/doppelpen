from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Optional


@dataclass
class Message:
    source: str
    text: str
    timestamp: Optional[str]
    session: str


def iter_json_lines(path: Path) -> Iterator[dict]:
    """Yield each JSON object line of a JSONL file, lazily.

    Blank lines, invalid JSON (e.g. a truncated last line of a log still being
    written) and non-object values are skipped. Unreadable files yield nothing.
    """
    try:
        handle = open(path, "r", encoding="utf-8", errors="replace")
    except OSError:
        return
    with handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except ValueError:
                continue
            if isinstance(record, dict):
                yield record


def as_str(value: Any) -> Optional[str]:
    return value if isinstance(value, str) else None
