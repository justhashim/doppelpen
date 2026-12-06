from __future__ import annotations

import argparse
import sys
from typing import Any, Callable, Dict, List, Optional

from . import __version__
from .store import NotInitialised

NOT_INITIALISED_MSG = "soundslikeme isn't set up yet. Run: soundslikeme setup"

# name -> register(subparsers). Each register adds one subparser and sets
# `func` as a default: func(args) -> int exit code.
COMMANDS: Dict[str, Callable[[Any], None]] = {}


class UserError(Exception):
    """Expected failure caused by bad input. Exits 1 with no traceback."""


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise UserError(message)


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(prog="soundslikeme", description="Learn your writing voice.")
    parser.add_argument("--version", action="version", version=f"soundslikeme {__version__}")
    subparsers = parser.add_subparsers(dest="command", metavar="COMMAND")
    for register in COMMANDS.values():
        register(subparsers)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        func = getattr(args, "func", None)
        if func is None:
            parser.print_help(sys.stderr)
            return 1
        return int(func(args))
    except SystemExit as exc:  # --help and --version
        return exc.code if isinstance(exc.code, int) else 0
    except NotInitialised:
        print(NOT_INITIALISED_MSG, file=sys.stderr)
        return 2
    except UserError as exc:
        print(f"soundslikeme: {exc}", file=sys.stderr)
        return 1
