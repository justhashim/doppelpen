"""Pick representative chat samples for the skill to show the agent."""
from __future__ import annotations

from typing import Dict, List, Optional, Set

from .text import normalize, words

MIN_WORDS = 15
MAX_WORDS = 200
DEDUPE_PREFIX = 60


def select(texts: List[str], limit: int = 150, sources: Optional[List[str]] = None) -> List[str]:
    """Choose up to `limit` samples from texts given newest first.

    Keeps texts of 15 to 200 words, drops near-duplicates (same first 60 characters after
    normalize), and round-robins across sources (one text per source per turn, in order of
    first appearance). Within a source the input order (newest first) is kept.
    `sources` is a parallel list naming each text's source; omitted means one source.
    """
    if limit <= 0:
        return []
    if sources is None:
        sources = [""] * len(texts)

    buckets: Dict[str, List[str]] = {}
    seen: Set[str] = set()
    for text, source in zip(texts, sources):
        if not MIN_WORDS <= len(words(text)) <= MAX_WORDS:
            continue
        key = normalize(text)[:DEDUPE_PREFIX]
        if key in seen:
            continue
        seen.add(key)
        buckets.setdefault(source, []).append(text)

    queues = list(buckets.values())
    out: List[str] = []
    turn = 0
    while len(out) < limit and any(turn < len(q) for q in queues):
        for queue in queues:
            if turn < len(queue) and len(out) < limit:
                out.append(queue[turn])
        turn += 1
    return out
