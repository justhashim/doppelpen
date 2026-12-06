from __future__ import annotations

import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from soundslikeme import extract
from soundslikeme.sources import claude_code
from soundslikeme.store import Store, read_jsonl, write_jsonl
from soundslikeme.text import normalize
from tests.helpers import TempHome, run_cli

FIX = Path(__file__).parent / "fixtures"
PROTECTED = ("posts", "corrections", "rules", "humor", "drafts_index")


def _user_line(text: str, ts: str) -> str:
    rec = {"type": "user", "isSidechain": False, "sessionId": "sess-x", "timestamp": ts,
           "message": {"role": "user", "content": text}}
    return json.dumps(rec) + "\n"


def make_fake_home(test: unittest.TestCase) -> Path:
    """Fake user home: synthetic fixtures for Claude Code and Codex, plus inline synthetic lines."""
    tmp = tempfile.TemporaryDirectory()
    test.addCleanup(tmp.cleanup)
    home = Path(tmp.name)
    cc = home / ".claude" / "projects" / "proj" / "session.jsonl"
    cc.parent.mkdir(parents=True)
    shutil.copy(FIX / "claude_code" / "session.jsonl", cc)
    cx = home / ".codex" / "sessions" / "2026" / "01" / "02" / "rollout-x.jsonl"
    cx.parent.mkdir(parents=True)
    shutil.copy(FIX / "codex" / "rollout.jsonl", cx)
    extra = home / ".claude" / "projects" / "proj" / "extra.jsonl"
    extra.write_text(
        _user_line("yes do it", "2026-01-03T10:00:00Z")
        + _user_line("ok thanks", "2026-01-03T10:00:01Z")
        + _user_line("Can you check why the build fails on CI, please.", "2026-01-03T10:00:02Z")
        + _user_line("can you check why the build fails on CI please", "2026-01-03T10:00:03Z")
        + _user_line("my key is sk-ant-abcdefghijklmnop1234 in the config, can you check it",
                     "2026-01-03T10:00:04Z")
        + _user_line('<pasted_content id="2a5f">PASTED JOB POST ZEBRA line</pasted_content id="2a5f">\n'
                     "the job post above is too vague, can you ask for the stack first",
                     "2026-01-03T10:00:05Z")
    )
    return home


class ExtractRunTests(TempHome):
    def setUp(self):
        super().setUp()
        self.store = Store()
        self.fake_home = make_fake_home(self)

    def test_setup_writes_prompts_and_report(self):
        report = extract.run(self.store, self.fake_home)
        rows = read_jsonl(self.store.prompts)
        self.assertEqual(report["kept_total"], len(rows))
        self.assertGreater(report["skipped"]["short"], 0)
        self.assertEqual(report["sources"]["claude_code"]["files"], 2)
        self.assertEqual(report["sources"]["codex"]["files"], 1)
        self.assertEqual(json.loads(self.store.extraction_report.read_text(encoding="utf-8")), report)
        self.assertEqual({r["source"] for r in rows}, {"claude_code", "codex"})
        self.assertTrue(all(set(r) == {"source", "text", "timestamp"} for r in rows))

    def test_skip_reasons_are_all_present(self):
        report = extract.run(self.store, self.fake_home)
        self.assertEqual(set(report["skipped"]), {"command", "pasted", "code", "short", "too_long", "non_english"})

    def test_secret_mid_sentence_is_redacted_and_message_kept(self):
        report = extract.run(self.store, self.fake_home)
        texts = [r["text"] for r in read_jsonl(self.store.prompts)]
        match = [t for t in texts if "can you check it" in t]
        self.assertEqual(len(match), 1)
        self.assertIn("my key is [REDACTED:key] in the config", match[0])
        self.assertNotIn("sk-ant-", match[0])
        self.assertGreaterEqual(report["redacted"]["key"], 1)

    def test_id_attributed_paste_is_stripped_from_prompts(self):
        extract.run(self.store, self.fake_home)
        texts = [r["text"] for r in read_jsonl(self.store.prompts)]
        match = [t for t in texts if "job post above is too vague" in t]
        self.assertEqual(len(match), 1)
        self.assertNotIn("ZEBRA", match[0])
        self.assertNotIn("pasted_content", match[0])
        self.assertEqual(match[0], "the job post above is too vague, can you ask for the stack first")

    def test_duplicates_are_deduped_by_normalised_text(self):
        extract.run(self.store, self.fake_home)
        texts = [r["text"] for r in read_jsonl(self.store.prompts)]
        keys = [normalize(t) for t in texts]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sum("build fails" in t for t in texts), 1)

    def test_only_limits_sources(self):
        report = extract.run(self.store, self.fake_home, only=["codex"])
        self.assertEqual(set(report["sources"]), {"codex"})
        self.assertTrue(all(r["source"] == "codex" for r in read_jsonl(self.store.prompts)))

    def test_rerun_keeps_learned_state(self):
        extract.run(self.store, self.fake_home)
        paths = [getattr(self.store, name) for name in PROTECTED]
        for p in paths:
            write_jsonl(p, [{"keep": True}])
        extract.run(self.store, self.fake_home)
        for p in paths:
            self.assertEqual(read_jsonl(p), [{"keep": True}])

    def test_run_writes_only_prompts_and_report(self):
        extract.run(self.store, self.fake_home)
        written = sorted(p.relative_to(self.home).as_posix() for p in self.home.rglob("*") if p.is_file())
        self.assertEqual(written, ["samples/extraction_report.json", "samples/prompts.jsonl"])


class SetupCliTests(TempHome):
    def setUp(self):
        super().setUp()
        self.fake_home = make_fake_home(self)
        patcher = mock.patch.object(Path, "home", return_value=self.fake_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_dry_run_counts_files_and_reads_nothing(self):
        with mock.patch.object(claude_code, "read", side_effect=AssertionError("read called")):
            code, out, err = run_cli("setup", "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("claude_code: 2 file(s)", out)
        self.assertIn("codex: 1 file(s)", out)
        self.assertFalse(Store().is_initialised())
        self.assertFalse(Store().prompts.exists())

    def test_declined_exits_0_and_writes_nothing(self):
        code, out, err = run_cli("setup", stdin="n\n")
        self.assertEqual(code, 0)
        self.assertIn("Read your messages from: claude_code, codex? [y/N]", out)
        self.assertFalse(Store().is_initialised())
        self.assertFalse(Store().prompts.exists())

    def test_empty_answer_counts_as_no(self):
        code, _, _ = run_cli("setup", stdin="\n")
        self.assertEqual(code, 0)
        self.assertFalse(Store().is_initialised())

    def test_yes_runs_and_prints_report(self):
        code, out, err = run_cli("setup", "--yes")
        self.assertEqual(code, 0, err)
        self.assertTrue(Store().is_initialised())
        self.assertIn("claude_code: 2 file(s)", out)
        self.assertIn("Redacted: key 1", out)

    def test_prompt_accepted_on_stdin(self):
        code, _, _ = run_cli("setup", stdin="y\n")
        self.assertEqual(code, 0)
        self.assertTrue(Store().is_initialised())

    def test_unknown_source_is_user_error(self):
        code, out, err = run_cli("setup", "--sources", "vim", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("unknown source: vim", err)
        self.assertNotIn("Traceback", err)

    def test_sources_filter(self):
        code, out, _ = run_cli("setup", "--yes", "--sources", "codex")
        self.assertEqual(code, 0)
        self.assertNotIn("claude_code", out)
        self.assertIn("codex: 1 file(s)", out)


if __name__ == "__main__":
    unittest.main()
