from __future__ import annotations

import argparse
import http.client
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

from . import __version__, check, corrections, drafts, extract, posts, redact, report, rules, sample, share, stats
from .errors import NotInitialised, UserError
from .importers import PLATFORMS, ImportFailed, Post, files, linkedin, medium, x
from .sources import SOURCES, discover
from .store import Store, read_jsonl, read_stdin_text, read_text_file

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
    except OSError as exc:
        reason = exc.strerror or str(exc)
        detail = "%s: %s" % (exc.filename, reason) if exc.filename else reason
        print(f"soundslikeme: {detail}", file=sys.stderr)
        return 1
    except (UnicodeError, zipfile.BadZipFile, ImportFailed, http.client.HTTPException) as exc:
        print(f"soundslikeme: {exc}", file=sys.stderr)
        return 1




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


def _register_import(subparsers: Any) -> None:
    p = subparsers.add_parser("import", help="add your posts from files, pasted text or Medium")
    p.add_argument("sources", nargs="+", metavar="PATH_OR_URL",
                   help="a file, a Medium export .zip, a Medium profile or post URL, or - for pasted text")
    p.add_argument("--platform", choices=PLATFORMS,
                   help="where the files or pasted text were published (required for those)")
    p.set_defaults(func=_cmd_import)


def _register_posts(subparsers: Any) -> None:
    p = subparsers.add_parser("posts", help="confirm or reject imported posts")
    p.set_defaults(func=_cmd_posts_usage)
    actions = p.add_subparsers(dest="action", metavar="ACTION")

    pending = actions.add_parser("pending", help="list posts waiting for your check")
    pending.add_argument("--page", type=int, default=1, help="page of 20 (default 1)")
    pending.set_defaults(func=_cmd_posts_pending)

    listing = actions.add_parser("list", help="list posts with their IDs")
    listing.add_argument("--status", choices=(posts.CONFIRMED, posts.PENDING, posts.REJECTED),
                         help="only posts with this status")
    listing.add_argument("--platform", choices=PLATFORMS, help="only posts from this platform")
    listing.set_defaults(func=_cmd_posts_list)

    for decision, verb in (("confirmed", "confirm"), ("rejected", "reject")):
        q = actions.add_parser(verb, help="mark posts as %s" % decision)
        q.add_argument("ids", nargs="*", metavar="ID", help="post IDs from 'posts pending'")
        q.add_argument("--page", type=int, help="act on every pending post on this page")
        q.set_defaults(func=_cmd_posts_decide, decision=decision)


_X_HOSTS = ("x.com", "twitter.com")
_LINKEDIN_NAMES = ("shares.csv",)
_X_NAMES = ("tweets.js", "tweet.js")
_PLATFORM_NEEDED = ("--platform is required for files and pasted text. Choose from: %s"
                    % ", ".join(PLATFORMS))


def _is_x_host(host: str) -> bool:
    return any(host == h or host.endswith("." + h) for h in _X_HOSTS)


def _zip_kind(path: Path) -> Optional[str]:
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
    except (zipfile.BadZipFile, OSError):
        raise UserError("%s isn't a readable zip file." % path.name)
    basenames = [PurePosixPath(name).name.lower() for name in names]
    if any(name in _X_NAMES for name in basenames):
        return "x"
    if any(name in _LINKEDIN_NAMES for name in basenames):
        return "linkedin"
    if any(PurePosixPath(name).parent.name == "posts" and name.lower().endswith(".html")
           for name in names):
        return "medium"
    return None


def _load_source(source: str, platform: Optional[str]) -> List[Post]:
    """Route one import source to its loader. Each loader returns all posts or raises."""
    if source == "-":
        if platform is None:
            raise UserError(_PLATFORM_NEEDED)
        return files.from_paste(read_stdin_text(), platform)
    if source.lower().startswith(("http://", "https://")):
        host = (urlparse(source).hostname or "").lower()
        if _is_x_host(host):
            return x.load_url(source)
        if medium.is_medium_url(source):
            if medium.is_post_url(source):
                return medium.load_post(source)
            return medium.load_feed(source)
        raise UserError("only Medium links can be imported from a URL. "
                        "For other sites, save the text to a file or paste it with -.")
    path = Path(source)
    if not path.is_file():
        raise UserError("no such file: %s" % source)
    if path.name.lower() in _LINKEDIN_NAMES:
        return linkedin.load_export(path)
    if path.name.lower() in _X_NAMES:
        return x.load_archive(path)
    if path.suffix.lower() == ".zip":
        kind = _zip_kind(path)
        if kind == "medium":
            return medium.load_export(path)
        if kind == "x":
            return x.load_archive(path)
        if kind == "linkedin":
            return linkedin.load_export(path)
        raise UserError("%s isn't a Medium, X or LinkedIn export." % path.name)
    if platform is None:
        raise UserError(_PLATFORM_NEEDED)
    return files.load(path, platform)


def _cmd_import(args: Any) -> int:
    store = Store()
    added = 0
    for source in args.sources:
        try:
            found = _load_source(source, args.platform)
        except ImportFailed as exc:
            raise UserError(str(exc))
        added += posts.add_pending(store, found)
    print("Added %d posts. Confirm the ones you wrote yourself: soundslikeme posts pending" % added)
    return 0


_POSTS_FOOTER = (
    "Confirm the posts you wrote yourself: soundslikeme posts confirm <id>... or --page N\n"
    "Reject posts written with AI help, and anything you didn't write: "
    "soundslikeme posts reject <id>... or --page N\n"
    "Only confirmed posts are used."
)


def _cmd_posts_usage(args: Any) -> int:
    raise UserError("choose an action: soundslikeme posts pending | list | confirm | reject")


def _cmd_posts_pending(args: Any) -> int:
    rows = posts.page(Store(), args.page)
    if not rows:
        print("No pending posts." if args.page == 1 else "No pending posts on page %d." % args.page)
        return 0
    for row in rows:
        snippet = " ".join(str(row.get("text", "")).split())[:60]
        print("%s  %s  %s  %s" % (row["id"], row.get("date") or "----------",
                                  row.get("platform", ""), snippet))
    print()
    print(_POSTS_FOOTER)
    return 0


def _cmd_posts_list(args: Any) -> int:
    rows = read_jsonl(Store().posts)
    if args.status:
        rows = [row for row in rows if row.get("status") == args.status]
    if args.platform:
        rows = [row for row in rows if row.get("platform") == args.platform]
    if not rows:
        print("No posts.")
        return 0
    for row in rows:
        shown, _ = redact.redact(str(row.get("text", "")))
        snippet = " ".join(shown.split())[:60]
        print("%s  %s  %s  %s" % (row["id"], row.get("platform", ""),
                                  row.get("status", ""), snippet))
    return 0


def _cmd_posts_decide(args: Any) -> int:
    store = Store()
    if args.page is not None and args.ids:
        raise UserError("give post IDs or --page, not both")
    if args.page is not None:
        ids = [str(row["id"]) for row in posts.page(store, args.page)]
        if not ids:
            print("No pending posts on page %d." % args.page)
            return 0
    elif args.ids:
        ids = list(args.ids)
    else:
        raise UserError("give one or more post IDs, or --page N")
    posts.set_status(store, ids, args.decision)
    print("%s %d post(s)." % ("Confirmed" if args.decision == "confirmed" else "Rejected", len(ids)))
    return 0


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
        missing = [name for name in only if name not in found]
        if missing:
            raise UserError("no chat history found for: %s" % ", ".join(missing))
        found = {name: files for name, files in found.items() if name in only}

    if args.dry_run:
        for name, files in found.items():
            print("%s: %d file(s)" % (name, len(files)))
        if not found:
            print("No chat history found.")
        return 0

    if not found:
        store = Store()
        if store.is_initialised() or store.prompts.exists():
            # Never overwrite existing samples with an empty read.
            print("No chat history found this time. Your existing samples are unchanged.")
            return 0
        # Nothing to read, so nothing to confirm: record an empty extraction (posts-only use).
        extract.run(store, user_home, only=[])
        print("No chat history found. You can still import your posts.")
        return 0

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
    for platform in ([args.platform] if args.platform else PLATFORMS):
        found = posts.confirmed(store, platform)
        if not found:
            continue
        print("## Posts (%s)" % platform)
        print()
        for post in found:
            shown, _ = redact.redact(post.text)
            for line in shown.splitlines():
                print(("> " + line) if line else ">")
            print()
    return 0


def _register_stats(subparsers: Any) -> None:
    p = subparsers.add_parser("stats", help="recompute your voice stats and print a summary")
    p.set_defaults(func=_cmd_stats)


def _register_humor(subparsers: Any) -> None:
    p = subparsers.add_parser("humor", help="record how many jokes a confirmed post has")
    p.add_argument("post_id", metavar="POST_ID", help="a confirmed post ID")
    p.add_argument("--jokes", type=int, required=True, help="number of jokes in the post")
    p.add_argument("--where", default="", help="comma-separated: opener, middle, last")
    p.set_defaults(func=_cmd_humor)


def _cmd_stats(args: Any) -> int:
    store = Store()
    store.require_init()
    result = stats.build(store)
    chat = result["chat"]
    print("Chat samples: %d message(s), %d word(s)" % (chat["messages"], chat["words"]))
    print("Sentence length (words): p10 %d, p50 %d, p90 %d"
          % (chat["sentence_len"]["p10"], chat["sentence_len"]["p50"], chat["sentence_len"]["p90"]))
    print("Per 1k words: em dash %s, semicolon %s, exclamation %s, question %s"
          % (chat["per_1k_words"]["em_dash"], chat["per_1k_words"]["semicolon"],
             chat["per_1k_words"]["exclamation"], chat["per_1k_words"]["question"]))
    print("Top words: " + (", ".join(w for w, _ in chat["top_words"][:10]) or "none"))
    print("AI-tell phrases you never use: %d of %d"
          % (len(chat["never_used"]), len(stats.load_phrases())))
    for name, block in result["platforms"].items():
        print("Posts (%s): %d post(s), %d word(s)" % (name, block["messages"], block["words"]))
    humor = result["humor"]["all"]
    humor_line = ("Humour: %d post(s) annotated, mean %s jokes per post"
                  % (humor["posts_annotated"], humor["jokes_per_post_mean"]))
    if humor["posts_annotated"] < 3:
        humor_line += " (too few posts to call it a habit)"
    print(humor_line)
    print("Wrote %s" % store.stats)
    return 0


def _cmd_humor(args: Any) -> int:
    store = Store()
    store.require_init()
    confirmed_ids = {post.id for post in posts.confirmed(store)}
    if args.post_id not in confirmed_ids:
        raise UserError("no confirmed post with id %s. Confirm it first: soundslikeme posts confirm %s"
                        % (args.post_id, args.post_id))
    where = [w.strip() for w in args.where.split(",") if w.strip()]
    if not where:
        raise UserError("--where needs at least one of: %s" % ", ".join(stats.HUMOR_POSITIONS))
    stats.record_humor(store, args.post_id, args.jokes, where)
    stats.build(store)
    print("Recorded %d joke(s) for post %s." % (args.jokes, args.post_id))
    return 0


def _read_text_arg(arg: str) -> str:
    if arg == "-":
        return read_stdin_text()
    path = Path(arg)
    if not path.is_file():
        raise UserError("no such file: %s" % arg)
    return read_text_file(path)


def _register_draft(subparsers: Any) -> None:
    p = subparsers.add_parser("draft", help="save a draft so your fixes can be learned")
    p.set_defaults(func=_cmd_draft_usage)
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    save = actions.add_parser("save", help="save a draft and print its id")
    save.add_argument("--platform", required=True, choices=PLATFORMS)
    save.add_argument("file", metavar="FILE", help="draft text file, or - for stdin")
    save.set_defaults(func=_cmd_draft_save)


def _register_correct(subparsers: Any) -> None:
    p = subparsers.add_parser("correct", help="record one sentence you fixed in a draft")
    p.add_argument("draft_id", metavar="DRAFT_ID")
    p.add_argument("--before", required=True)
    p.add_argument("--after", required=True)
    p.add_argument("--note", default="")
    p.add_argument("--kind", default="")
    p.set_defaults(func=_cmd_correct)


def _register_learn(subparsers: Any) -> None:
    p = subparsers.add_parser("learn", help="learn from your edits to a draft")
    p.add_argument("draft_id", metavar="DRAFT_ID")
    p.add_argument("--final", metavar="FILE", help="final text file or -; default: the draft file as it is now")
    p.set_defaults(func=_cmd_learn)


def _register_posted(subparsers: Any) -> None:
    p = subparsers.add_parser("posted", help="learn from the version you actually published")
    p.add_argument("draft_id", nargs="?", metavar="DRAFT_ID")
    p.add_argument("--final", metavar="FILE", help="the published text file, or -")
    p.add_argument("--auto", action="store_true", help="list confirmed posts that look like a draft")
    p.add_argument("--accept", metavar="DRAFT_ID:POST_ID", help="learn from this draft and post pair")
    p.set_defaults(func=_cmd_posted)


def _register_rules(subparsers: Any) -> None:
    p = subparsers.add_parser("rules", help="approve, decline or remove learned rules")
    p.set_defaults(func=_cmd_rules_usage)
    actions = p.add_subparsers(dest="action", metavar="ACTION")
    actions.add_parser("pending", help="kinds of correction that could become a rule").set_defaults(
        func=_cmd_rules_pending)
    actions.add_parser("list", help="active rules").set_defaults(func=_cmd_rules_list)
    add = actions.add_parser("add", help="approve a rule for a kind")
    add.add_argument("--kind", required=True)
    add.add_argument("--text", required=True)
    add.add_argument("--avoid", metavar="PHRASE", default=None)
    add.set_defaults(func=_cmd_rules_add)
    decline = actions.add_parser("decline", help="decline a kind so it is never proposed again")
    decline.add_argument("--kind", required=True)
    decline.set_defaults(func=_cmd_rules_decline)
    rm = actions.add_parser("rm", help="remove an active rule by its number")
    rm.add_argument("n", metavar="N", type=int)
    rm.set_defaults(func=_cmd_rules_rm)


def _cmd_rules_usage(args: Any) -> int:
    raise UserError("choose an action: rules pending | list | add | decline | rm")


def _cmd_rules_pending(args: Any) -> int:
    store = Store()
    store.require_init()
    found = rules.pending(store)
    if not found:
        print("No pending rules.")
    for item in found:
        print("%s (%d corrections)" % (item["kind"], item["count"]))
        for ex in item["examples"]:
            print("  - %s -> %s" % (ex["before"], ex["after"]))
        print("  approve: rules add --kind %s --text TEXT | decline: rules decline --kind %s"
              % (item["kind"], item["kind"]))
    return 0


def _cmd_rules_list(args: Any) -> int:
    store = Store()
    store.require_init()
    active = rules.active(store)
    if not active:
        print("No active rules.")
    for r in active:
        suffix = ' (avoid: "%s")' % r["avoid"] if r.get("avoid") else ""
        print("%d. [%s] %s%s" % (r["n"], r["kind"], r["text"], suffix))
    return 0


def _cmd_rules_add(args: Any) -> int:
    store = Store()
    store.require_init()
    row = rules.add(store, args.kind, args.text, avoid=args.avoid)
    print("Added rule %d for %s." % (row["n"], row["kind"]))
    return 0


def _cmd_rules_decline(args: Any) -> int:
    store = Store()
    store.require_init()
    rules.decline(store, args.kind)
    print("Declined %s." % args.kind)
    return 0


def _cmd_rules_rm(args: Any) -> int:
    store = Store()
    store.require_init()
    rules.remove(store, args.n)
    print("Removed rule %d." % args.n)
    return 0


def _cmd_draft_usage(args: Any) -> int:
    raise UserError("choose an action: soundslikeme draft save")


def _cmd_draft_save(args: Any) -> int:
    store = Store()
    store.require_init()
    text = _read_text_arg(args.file)
    if not text.strip():
        raise UserError("the draft is empty")
    print(drafts.save(store, text, args.platform))
    return 0


def _cmd_correct(args: Any) -> int:
    store = Store()
    store.require_init()
    try:
        corrections.add(store, args.draft_id, args.before, args.after,
                        note=args.note, kind=args.kind, origin="chat")
    except ValueError as exc:
        raise UserError(str(exc))
    print("Recorded correction for draft %s." % args.draft_id)
    return 0


def _cmd_learn(args: Any) -> int:
    store = Store()
    store.require_init()
    final = _read_text_arg(args.final) if args.final else None
    try:
        count = corrections.learn(store, args.draft_id, final, origin="file")
    except ValueError as exc:
        raise UserError(str(exc))
    print("Learned %d correction(s) from draft %s." % (count, args.draft_id))
    return 0


def _cmd_posted(args: Any) -> int:
    store = Store()
    store.require_init()
    modes = [bool(args.auto), bool(args.accept), bool(args.final)]
    if sum(modes) != 1:
        raise UserError("use one of: posted DRAFT_ID --final FILE | posted --auto | posted --accept DRAFT_ID:POST_ID")
    try:
        if args.auto:
            found = corrections.match_posted(store)
            if not found:
                print("No published posts match a draft.")
            for row in found:
                print("%s:%s  %.2f" % (row["draft_id"], row["post_id"], row["ratio"]))
            if found:
                print("Learn from one: soundslikeme posted --accept DRAFT_ID:POST_ID")
            return 0
        if args.accept:
            draft_id, _, post_id = args.accept.partition(":")
            by_id = {p.id: p for p in posts.confirmed(store)}
            if not draft_id or post_id not in by_id:
                raise UserError("--accept needs DRAFT_ID:POST_ID with a confirmed post id")
            count = corrections.learn(store, draft_id, by_id[post_id].text, origin="posted", post_id=post_id)
            drafts.mark_posted(store, draft_id, post_id)
        else:
            if not args.draft_id:
                raise UserError("posted --final needs a DRAFT_ID")
            draft_id = args.draft_id
            count = corrections.learn(store, draft_id, _read_text_arg(args.final), origin="posted")
            drafts.mark_posted(store, draft_id)
    except ValueError as exc:
        raise UserError(str(exc))
    print("Learned %d correction(s) from the published version of draft %s." % (count, draft_id))
    return 0


COMMANDS["setup"] = _register_setup
COMMANDS["samples"] = _register_samples
COMMANDS["import"] = _register_import
COMMANDS["posts"] = _register_posts
COMMANDS["stats"] = _register_stats
COMMANDS["humor"] = _register_humor
COMMANDS["draft"] = _register_draft
COMMANDS["correct"] = _register_correct
COMMANDS["learn"] = _register_learn
COMMANDS["posted"] = _register_posted
COMMANDS["rules"] = _register_rules
COMMANDS["check"] = check.register
COMMANDS["show"] = report.register_show
COMMANDS["export"] = report.register_export
COMMANDS["card"] = share.register_card
COMMANDS["quiz"] = share.register_quiz
