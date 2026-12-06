from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


class HomeIsolationTests(unittest.TestCase):
    def test_suite_does_not_touch_real_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["HOME"] = tmp
            env["USERPROFILE"] = tmp
            env.pop("DOPPELPEN_HOME", None)

            proc = subprocess.run(
                [sys.executable, "-m", "unittest", "tests.test_check"],
                cwd=REPO_ROOT,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertFalse(
                (Path(tmp) / ".doppelpen").exists(),
                "test suite wrote .doppelpen to HOME",
            )


if __name__ == "__main__":
    unittest.main()
