"""Setup pipeline: discover history files, read typed messages, clean, redact, dedupe, store."""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional, Set

from . import filters, redact, sources
from .store import Store, write_json, write_jsonl
from .text import normalize

SKIP_REASONS = ("command", "pasted", "code", "short", "too_long", "non_english")


def run(store: Store, user_home: Path, only: Optional[List[str]] = None) -> dict:
    """Rebuild the prompts file and extraction report from the user's chat history.

    Only store.prompts and store.extraction_report are written; learned state is untouched.
    """
    found = sources.discover(Path(user_home))
    if only is not None:
        found = {name: files for name, files in found.items() if name in only}

    report: dict = {
        "sources": {},
        "skipped": {reason: 0 for reason in SKIP_REASONS},
        "redacted": {},
        "kept_total": 0,
    }
    rows: List[dict] = []
    seen: Set[str] = set()
    for name, files in found.items():
        module = sources.SOURCES[name]
        per_source = {"files": len(files), "read": 0, "kept": 0}
        report["sources"][name] = per_source
        for path in files:
            for msg in module.read(path):
                per_source["read"] += 1
                cleaned, reason = filters.clean(msg.text)
                if cleaned is None:
                    report["skipped"][reason] = report["skipped"].get(reason, 0) + 1
                    continue
                redacted, hits = redact.redact(cleaned)
                key = normalize(redacted)
                if key in seen:
                    continue
                seen.add(key)
                per_source["kept"] += 1
                report["kept_total"] += 1
                for kind, count in hits.items():
                    report["redacted"][kind] = report["redacted"].get(kind, 0) + count
                rows.append({"source": msg.source, "text": redacted, "timestamp": msg.timestamp})

    write_jsonl(store.prompts, rows)
    write_json(store.extraction_report, report)
    return report
