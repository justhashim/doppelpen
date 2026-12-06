from __future__ import annotations

from pathlib import Path
from types import ModuleType
from typing import Dict, List

from . import claude_code, codex, cursor, gemini
from ._common import Message

# Adding a source = a new module with NAME/find/read plus one entry here.
SOURCES: Dict[str, ModuleType] = {
    claude_code.NAME: claude_code,
    codex.NAME: codex,
    gemini.NAME: gemini,
    cursor.NAME: cursor,
}


def discover(user_home: Path) -> Dict[str, List[Path]]:
    """Map source name -> history files found under user_home (present sources only)."""
    found = {}
    for name, module in SOURCES.items():
        files = module.find(Path(user_home))
        if files:
            found[name] = files
    return found


__all__ = ["Message", "SOURCES", "discover"]
