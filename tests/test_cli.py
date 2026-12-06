from __future__ import annotations

import unittest

from soundslikeme import cli
from soundslikeme.store import Store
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


if __name__ == "__main__":
    unittest.main()
