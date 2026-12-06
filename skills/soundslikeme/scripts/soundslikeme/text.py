from __future__ import annotations

import re
from typing import List

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_WORD = re.compile(r"[A-Za-z0-9]+(?:['\u2019][A-Za-z0-9]+)*")
_PUNCT = re.compile(r"[^\w\s]")
_SPACE = re.compile(r"\s+")


def split_sentences(text: str) -> List[str]:
    """Split on newlines, and after .!? runs followed by whitespace."""
    out: List[str] = []
    for line in text.splitlines():
        for piece in _SENTENCE_END.split(line):
            piece = piece.strip()
            if piece:
                out.append(piece)
    return out


def words(text: str) -> List[str]:
    return _WORD.findall(text)


def normalize(text: str) -> str:
    """Lowercase, drop punctuation, collapse whitespace. For dedupe and matching."""
    return _SPACE.sub(" ", _PUNCT.sub("", text.lower())).strip()
