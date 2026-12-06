from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Tuple
from unittest import mock

from soundslikeme import cli


class TempHome(unittest.TestCase):
    """Base test case: SOUNDSLIKEME_HOME points at a fresh temp dir for each test."""

    def setUp(self) -> None:
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"SOUNDSLIKEME_HOME": str(self.home)})
        patcher.start()
        self.addCleanup(patcher.stop)


def run_cli(*args: str, stdin: str = "") -> Tuple[int, str, str]:
    """Run cli.main with captured streams. Returns (exit_code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    old_stdin = sys.stdin
    sys.stdin = io.StringIO(stdin)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(list(args))
    finally:
        sys.stdin = old_stdin
    return code, out.getvalue(), err.getvalue()
