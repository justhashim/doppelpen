from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any, List, Optional


class NotInitialised(Exception):
    """Raised when a command needs the store but `setup` has not run."""


def home() -> Path:
    env = os.environ.get("SOUNDSLIKEME_HOME")
    return Path(env) if env else Path.home() / ".soundslikeme"


def _atomic_write(path: Path, data: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(data)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def read_jsonl(path: Path) -> List[dict]:
    """Missing file gives []. Lines that are not valid JSON are skipped."""
    path = Path(path)
    if not path.exists():
        return []
    rows: List[dict] = []
    # Split on "\n" only: str.splitlines() also breaks on U+2028, U+2029 and U+0085,
    # which json.dumps(ensure_ascii=False) writes raw inside string values.
    for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return rows


def write_jsonl(path: Path, rows: List[dict]) -> None:
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    _atomic_write(Path(path), text)


def append_jsonl(path: Path, row: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_json(path: Path, default: Any = None) -> Any:
    path = Path(path)
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return default


def write_json(path: Path, obj: Any) -> None:
    _atomic_write(Path(path), json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


class Store:
    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root is not None else home()

    @property
    def prompts(self) -> Path:
        return self.root / "samples" / "prompts.jsonl"

    @property
    def extraction_report(self) -> Path:
        return self.root / "samples" / "extraction_report.json"

    @property
    def posts(self) -> Path:
        return self.root / "writing" / "posts.jsonl"

    @property
    def stats(self) -> Path:
        return self.root / "stats.json"

    @property
    def humor(self) -> Path:
        return self.root / "humor.jsonl"

    @property
    def profile(self) -> Path:
        return self.root / "profile.md"

    @property
    def drafts_dir(self) -> Path:
        return self.root / "drafts"

    @property
    def drafts_index(self) -> Path:
        return self.root / "drafts" / "index.jsonl"

    @property
    def corrections(self) -> Path:
        return self.root / "corrections.jsonl"

    @property
    def rules(self) -> Path:
        return self.root / "rules.jsonl"

    @property
    def share_dir(self) -> Path:
        return self.root / "share"

    def is_initialised(self) -> bool:
        return self.extraction_report.exists()

    def require_init(self) -> None:
        if not self.is_initialised():
            raise NotInitialised(str(self.root))
