"""Shareable artefacts: the voice card and the which-one-is-mine quiz."""
from __future__ import annotations

from typing import Any

from . import card, quiz


def register_card(subparsers: Any) -> None:
    card.register(subparsers)


def register_quiz(subparsers: Any) -> None:
    quiz.register(subparsers)
