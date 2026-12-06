from __future__ import annotations

import shutil
import tempfile
import types
import unittest
from pathlib import Path

from soundslikeme import sources
from soundslikeme.sources import claude_code, codex

FIX = Path(__file__).parent / "fixtures"
CC = FIX / "claude_code" / "session.jsonl"
CX = FIX / "codex" / "rollout.jsonl"


class ClaudeCodeTests(unittest.TestCase):
    def test_yields_only_typed_user_text(self):
        msgs = list(claude_code.read(CC))
        self.assertEqual([m.text for m in msgs],
                         ["honestly i have no idea why this works", "make the second line funnier"])
        self.assertEqual(msgs[0].source, "claude_code")
        self.assertEqual(msgs[0].session, "sess-1")
        self.assertEqual(msgs[0].timestamp, "2026-01-01T10:00:00Z")

    def test_compaction_summary_and_transcript_only_records_are_skipped(self):
        texts = [m.text for m in claude_code.read(CC)]
        self.assertFalse(any("being continued from a previous conversation" in t for t in texts))
        self.assertFalse(any("transcript view" in t for t in texts))

    def test_truncated_last_line_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "s.jsonl"
            shutil.copy(CC, tmp)
            with open(tmp, "a") as f:
                f.write('{"type":"user","message":{"ro')
            self.assertEqual(len(list(claude_code.read(tmp))), 2)

    def test_invalid_json_line_mid_file_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "s.jsonl"
            tmp.write_text("not json\n" + CC.read_text())
            self.assertEqual(len(list(claude_code.read(tmp))), 2)

    def test_read_is_lazy(self):
        self.assertIsInstance(claude_code.read(CC), types.GeneratorType)


class CodexTests(unittest.TestCase):
    def test_uses_event_msg_and_skips_injected_context(self):
        msgs = list(codex.read(CX))
        self.assertEqual([m.text for m in msgs],
                         ["can you rename that function, it reads badly", "nice, now add a test"])
        self.assertEqual(msgs[0].source, "codex")
        self.assertEqual(msgs[0].session, "rollout")

    def test_new_format_reads_typed_response_item_user_messages(self):
        msgs = list(codex.read(FIX / "codex" / "rollout_new.jsonl"))
        self.assertEqual([m.text for m in msgs],
                         ["the button looks off, can you nudge it left", "perfect, ship it"])
        self.assertEqual(msgs[0].timestamp, "2026-02-01T09:00:04Z")

    def test_whole_tagged_block_is_injected(self):
        self.assertTrue(codex._is_injected("<foo bar=1>\nx\n</foo>"))
        self.assertFalse(codex._is_injected("<b>hi</b> there, a real message"))

    def test_read_keeps_multi_block_text_and_skips_single_block(self):
        import json
        texts = ["<code>x</code> is wrong, so is <code>y</code>",
                 "<div>a</div>\n<div>b</div>",
                 "<environment_context>\n<cwd>/tmp</cwd>\n</environment_context>",
                 "<note>\nsome injected block\n</note>"]
        with tempfile.TemporaryDirectory() as d:
            tmp = Path(d) / "rollout-t.jsonl"
            tmp.write_text("".join(json.dumps({"type": "event_msg", "payload": {
                "type": "user_message", "message": t}}) + "\n" for t in texts))
            self.assertEqual([m.text for m in codex.read(tmp)], texts[:2])

    def test_read_is_lazy(self):
        self.assertIsInstance(codex.read(CX), types.GeneratorType)


class DiscoverTests(unittest.TestCase):
    def test_discover_finds_only_present_sources(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            f = home / ".codex" / "sessions" / "2026" / "01" / "02" / "rollout-x.jsonl"
            f.parent.mkdir(parents=True)
            shutil.copy(CX, f)
            self.assertEqual(sources.discover(home), {"codex": [f]})

    def test_discover_finds_claude_code(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            f = home / ".claude" / "projects" / "proj" / "a.jsonl"
            f.parent.mkdir(parents=True)
            shutil.copy(CC, f)
            self.assertEqual(sources.discover(home), {"claude_code": [f]})

    def test_discover_empty_home(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(sources.discover(Path(d)), {})


if __name__ == "__main__":
    unittest.main()


class ClaudeConfigDirTests(unittest.TestCase):
    def test_find_honours_claude_config_dir(self):
        import os
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "home"
            (home / ".claude" / "projects" / "p").mkdir(parents=True)
            (home / ".claude" / "projects" / "p" / "old.jsonl").write_text("{}\n", encoding="utf-8")
            cfg = Path(tmp) / "cfg"
            (cfg / "projects" / "q").mkdir(parents=True)
            (cfg / "projects" / "q" / "new.jsonl").write_text("{}\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(cfg)}):
                self.assertEqual([p.name for p in claude_code.find(home)], ["new.jsonl"])
            env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertEqual([p.name for p in claude_code.find(home)], ["old.jsonl"])
