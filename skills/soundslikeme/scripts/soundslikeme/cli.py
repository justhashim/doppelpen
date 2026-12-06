from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from . import __version__, extract, sample
from .errors import NotInitialised, UserError
from .sources import SOURCES, discover
from .store import Store, read_jsonl

NOT_INITIALISED_MSG = "soundslikeme isn't set up yet. Run: soundslikeme setup"

# name -> register(subparsers). Each register adds one subparser and sets
# `func` as a default: func(args) -> int exit code.
COMMANDS: Dict[str, Callable[[Any], None]] = {}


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


PLATFORMS = ("linkedin", "x", "medium", "blog")


def _register_setup(subparsers: Any) -> None:
    p = subparsers.add_parser("setup", help="read your chat history and store your messages")
    p.add_argument("--dry-run", action="store_true",
                   help="count history files per source and read nothing")
    p.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    p.add_argument("--sources", help="comma-separated subset of: " + ", ".join(SOURCES))
    p.set_defaults(func=_cmd_setup)


def _register_samples(subparsers: Any) -> None:
    p = subparsers.add_parser("samples", help="print writing samples as Markdown")
    p.add_argument("--limit", type=int, default=150, help="maximum chat samples (default 150)")
    p.add_argument("--platform", choices=PLATFORMS, help="platform for post samples")
    p.set_defaults(func=_cmd_samples)


def _selected_sources(arg: Optional[str]) -> Optional[List[str]]:
    if arg is None:
        return None
    names = [name.strip() for name in arg.split(",") if name.strip()]
    unknown = [name for name in names if name not in SOURCES]
    if not names or unknown:
        raise UserError("unknown source: %s. Choose from: %s"
                        % (", ".join(unknown) or arg, ", ".join(SOURCES)))
    return names


def _cmd_setup(args: Any) -> int:
    only = _selected_sources(args.sources)
    user_home = Path.home()
    found = discover(user_home)
    if only is not None:
        found = {name: files for name, files in found.items() if name in only}

    if args.dry_run:
        for name, files in found.items():
            print("%s: %d file(s)" % (name, len(files)))
        if not found:
            print("No chat history found.")
        return 0
    if not found:
        raise UserError("no chat history found under your home folder")

    if not args.yes:
        print("Read your messages from: %s? [y/N] " % ", ".join(found), end="")
        sys.stdout.flush()
        if sys.stdin.readline().strip().lower() not in ("y", "yes"):
            print("Nothing read or stored.")
            return 0

    store = Store()
    report = extract.run(store, user_home, only=list(found))
    for name, counts in report["sources"].items():
        print("%s: %d file(s), %d message(s) read, %d kept"
              % (name, counts["files"], counts["read"], counts["kept"]))
    skipped = ", ".join("%s %d" % (reason, n) for reason, n in report["skipped"].items())
    print("Skipped: " + skipped)
    redacted = ", ".join("%s %d" % (kind, n) for kind, n in sorted(report["redacted"].items()))
    print("Redacted: " + (redacted or "nothing"))
    print("Kept %d message(s) in %s" % (report["kept_total"], store.prompts))
    return 0


def _cmd_samples(args: Any) -> int:
    store = Store()
    store.require_init()
    if args.limit < 1:
        raise UserError("--limit must be at least 1")
    rows = read_jsonl(store.prompts)
    rows.sort(key=lambda row: str(row.get("timestamp") or ""), reverse=True)
    picked = sample.select(
        [str(row.get("text", "")) for row in rows],
        limit=args.limit,
        sources=[str(row.get("source", "")) for row in rows],
    )
    print("## Chat samples")
    print()
    if not picked:
        print("_No chat samples yet._")
    for text in picked:
        for line in text.splitlines():
            print(("> " + line) if line else ">")
        print()
    return 0


COMMANDS["setup"] = _register_setup
COMMANDS["samples"] = _register_samples
