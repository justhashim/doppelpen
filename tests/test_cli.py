from __future__ import annotations

import contextlib
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from soundslikeme import cli, drafts, posts
from soundslikeme.importers import make_post
from soundslikeme.store import Store, read_json, write_json
from tests.helpers import TempHome, run_cli


def _register_dummy(subparsers):
    p = subparsers.add_parser("dummy")
    p.set_defaults(func=_dummy_handler)


def _dummy_handler(args):
    Store().require_init()
    return 0


class TestCli(TempHome):
    def setUp(self):
        super().setUp()
        cli.COMMANDS["dummy"] = _register_dummy
        self.addCleanup(cli.COMMANDS.pop, "dummy", None)

    def test_version(self):
        self.assertEqual(run_cli("--version"), (0, "soundslikeme 0.1.0\n", ""))

    def test_uninitialised_exit_2(self):
        code, out, err = run_cli("dummy")
        self.assertEqual(code, 2)
        self.assertIn("Run: soundslikeme setup", err)
        self.assertNotIn("Traceback", err)

    def test_initialised_command_runs(self):
        Store().extraction_report.parent.mkdir(parents=True)
        Store().extraction_report.write_text("{}", encoding="utf-8")
        code, _, err = run_cli("dummy")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")

    def test_bad_args_exit_1_without_traceback(self):
        code, _, err = run_cli("--no-such-flag")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_no_command_exit_1(self):
        code, out, err = run_cli()
        self.assertEqual(code, 1)
        self.assertIn("usage:", err)



class NoTracebackTests(TempHome):
    """Final wave item 1: user-facing failures exit 1 with one line, never a traceback."""

    def setUp(self):
        super().setUp()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        write_json(Store().extraction_report, {})
        write_json(Store().stats, {"version": 1, "chat": {"messages": 0, "words": 0}})
        self.bad = self.tmp / "bad.txt"
        self.bad.write_bytes(b"caf\xe9 \xff\xfe not utf8")

    def _assert_clean(self, result, needle):
        code, _, err = result
        self.assertEqual(code, 1, err)
        self.assertNotIn("Traceback", err)
        self.assertIn(needle, err)
        self.assertEqual(len(err.strip().splitlines()), 1, err)

    def test_check_non_utf8_file(self):
        self._assert_clean(run_cli("check", str(self.bad), "--platform", "x"), "bad.txt isn't UTF-8 text.")

    def test_draft_save_non_utf8_file(self):
        self._assert_clean(run_cli("draft", "save", "--platform", "x", str(self.bad)),
                           "bad.txt isn't UTF-8 text.")

    def test_learn_final_non_utf8_file(self):
        self._assert_clean(run_cli("learn", "d1", "--final", str(self.bad)), "bad.txt isn't UTF-8 text.")

    def test_posted_final_non_utf8_file(self):
        self._assert_clean(run_cli("posted", "d1", "--final", str(self.bad)), "bad.txt isn't UTF-8 text.")

    def test_non_utf8_stdin(self):
        class BadStdin:
            def read(self):
                raise UnicodeDecodeError("utf-8", b"\xff", 0, 1, "invalid start byte")

        old = sys.stdin
        sys.stdin = BadStdin()
        self.addCleanup(setattr, sys, "stdin", old)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["check", "-", "--platform", "x"])
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err.getvalue())
        self.assertIn("UTF-8", err.getvalue())

    def test_read_json_non_utf8_gives_default(self):
        path = self.tmp / "x.json"
        path.write_bytes(b"\xff\xfe{")
        self.assertEqual(read_json(path, {"d": 1}), {"d": 1})

    def test_unwritable_out_paths(self):
        ids = []
        for i in range(3):
            p = make_post("x", "Confirmed post number %d about things." % i, origin="file")
            posts.add_pending(Store(), [p])
            posts.set_status(Store(), [p.id], posts.CONFIRMED)
            ids.append(p.id)
        did = drafts.save(Store(), "A generated draft.", "x")
        blocked = str(self.bad / "sub" / "f.out")  # parent is a file: cannot be created
        for args in (["export"], ["card"],
                     ["quiz", "--real", ",".join(ids), "--generated", did]):
            code, _, err = run_cli(*args, "--out", blocked)
            self.assertEqual(code, 1, "%s: %s" % (args[0], err))
            self.assertNotIn("Traceback", err)
            self.assertTrue(err.startswith("soundslikeme: "), err)

    def test_main_catches_belt_and_braces(self):
        from soundslikeme.importers import ImportFailed
        cases = [OSError(5, "disk on fire"), UnicodeEncodeError("ascii", "x", 0, 1, "bad"),
                 zipfile.BadZipFile("bad zip"), ImportFailed("could not import"),
                 http.client.BadStatusLine("junk")]
        for exc in cases:
            with mock.patch("soundslikeme.cli._cmd_stats", side_effect=exc):
                code, _, err = run_cli("stats")
            self.assertEqual(code, 1, repr(exc))
            self.assertTrue(err.startswith("soundslikeme: "), err)
            self.assertNotIn("Traceback", err)


class PlatformChoicesTests(TempHome):
    def test_check_platform_typo_is_user_error(self):
        write_json(Store().extraction_report, {})
        code, _, err = run_cli("check", "-", "--platform", "linkdin", stdin="Hello there.")
        self.assertEqual(code, 1)
        self.assertIn("invalid choice", err)
        self.assertNotIn("Traceback", err)


class ZeroHistorySetupTests(TempHome):
    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.user_home = Path(tmp.name)
        for key, value in (("HOME", str(self.user_home)),):
            patcher = mock.patch.dict(os.environ, {key: value})
            patcher.start()
            self.addCleanup(patcher.stop)
        env = dict(os.environ)
        env.pop("CLAUDE_CONFIG_DIR", None)
        patcher = mock.patch.dict(os.environ, env, clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        patcher = mock.patch.object(Path, "home", return_value=self.user_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_setup_yes_with_no_history_initialises(self):
        code, out, err = run_cli("setup", "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("No chat history found. You can still import your posts.", out)
        self.assertTrue(Store().is_initialised())
        report = json.loads(Store().extraction_report.read_text(encoding="utf-8"))
        self.assertEqual(report["kept_total"], 0)
        self.assertEqual(report["sources"], {})

    def _seed_store(self):
        store = Store()
        store.prompts.parent.mkdir(parents=True, exist_ok=True)
        store.prompts.write_bytes(b'{"source": "claude_code", "text": "keep me", "timestamp": "t"}\n')
        store.extraction_report.write_bytes(b'{"sources": {}, "kept_total": 1}\n')
        return store

    def test_setup_with_no_history_leaves_existing_store_byte_identical(self):
        store = self._seed_store()
        before = (store.prompts.read_bytes(), store.extraction_report.read_bytes())
        code, out, err = run_cli("setup", "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("No chat history found this time. Your existing samples are unchanged.", out)
        self.assertEqual((store.prompts.read_bytes(), store.extraction_report.read_bytes()), before)

    def test_setup_with_samples_but_no_report_leaves_prompts_byte_identical(self):
        store = Store()
        store.prompts.parent.mkdir(parents=True, exist_ok=True)
        store.prompts.write_bytes(b'{"source": "claude_code", "text": "keep me", "timestamp": "t"}\n')
        before = store.prompts.read_bytes()
        code, out, err = run_cli("setup", "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("No chat history found this time. Your existing samples are unchanged.", out)
        self.assertEqual(store.prompts.read_bytes(), before)
        self.assertFalse(store.extraction_report.exists())

    def test_setup_sources_named_but_not_found_is_user_error(self):
        code, out, err = run_cli("setup", "--yes", "--sources", "claude_code")
        self.assertEqual(code, 1)
        self.assertIn("claude_code", err)
        self.assertNotIn("Traceback", err)
        self.assertFalse(Store().is_initialised())

    def test_setup_sources_named_but_not_found_leaves_store_untouched(self):
        store = self._seed_store()
        before = (store.prompts.read_bytes(), store.extraction_report.read_bytes())
        code, _, _ = run_cli("setup", "--yes", "--sources", "claude_code")
        self.assertEqual(code, 1)
        self.assertEqual((store.prompts.read_bytes(), store.extraction_report.read_bytes()), before)

    def test_setup_dry_run_unchanged(self):
        code, out, _ = run_cli("setup", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("No chat history found.", out)
        self.assertFalse(Store().is_initialised())

    def test_posts_only_path_end_to_end(self):
        self.assertEqual(run_cli("setup", "--yes")[0], 0)
        text = ("Shipped the tiny thing today and it works. Honestly I did not expect that. "
                "The second try was cleaner than the first one.")
        code, out, err = run_cli("import", "-", "--platform", "linkedin", stdin=text)
        self.assertEqual(code, 0, err)
        pending = posts.page(Store(), 1)
        self.assertEqual(len(pending), 1)
        self.assertEqual(run_cli("posts", "confirm", pending[0]["id"])[0], 0)
        code, out, err = run_cli("samples")
        self.assertEqual(code, 0, err)
        self.assertIn("_No chat samples yet._", out)
        self.assertIn("Shipped the tiny thing", out)
        code, out, err = run_cli("stats")
        self.assertEqual(code, 0, err)
        self.assertIn("Chat samples: 0 message(s)", out)
        self.assertIn("Posts (linkedin): 1 post(s)", out)
        code, out, err = run_cli("check", "-", "--platform", "linkedin", stdin="A fine sentence here.")
        self.assertEqual(code, 0, err)
        self.assertNotIn("Traceback", err)
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="A fine sentence here. Another — one.")
        self.assertEqual(code, 0, err)


if __name__ == "__main__":
    unittest.main()
