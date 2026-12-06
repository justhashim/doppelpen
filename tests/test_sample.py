from __future__ import annotations

import unittest
from pathlib import Path
from unittest import mock

from soundslikeme import sample
from soundslikeme.store import Store, write_json, write_jsonl
from tests.helpers import TempHome, run_cli
from tests.test_extract import make_fake_home


def long_text(i: int, words: int = 16) -> str:
    return "message %d " % i + " ".join(["word"] * (words - 2))


class SelectTests(unittest.TestCase):
    def test_limit(self):
        texts = [long_text(i) for i in range(10)]
        self.assertEqual(len(sample.select(texts, limit=3)), 3)
        self.assertEqual(sample.select(texts, limit=0), [])

    def test_word_bounds(self):
        short = "only four words here"
        ok = long_text(1, 15)
        too_long = long_text(2, 201)
        self.assertEqual(sample.select([short, ok, too_long]), [ok])

    def test_near_duplicates_skipped_by_normalised_prefix(self):
        a = "Please refactor this function so it reads better for the next reviewer, thanks a lot!"
        b = "please refactor this function so it reads better for the next reviewer thanks a lot"
        c = "Something else entirely, with more than fifteen words in this really particular sentence to pass."
        self.assertEqual(sample.select([a, b, c]), [a, c])

    def test_round_robin_across_sources_keeps_order_within_source(self):
        claude = [long_text(i) for i in range(3)]
        codex = [long_text(10 + i) for i in range(2)]
        texts = [claude[0], codex[0], claude[1], codex[1], claude[2]]
        sources = ["claude_code", "codex", "claude_code", "codex", "claude_code"]
        self.assertEqual(sample.select(texts, limit=4, sources=sources),
                         [claude[0], codex[0], claude[1], codex[1]])

    def test_limit_applies_after_round_robin(self):
        texts = [long_text(i) for i in range(4)]
        sources = ["a", "b", "a", "b"]
        self.assertEqual(sample.select(texts, limit=2, sources=sources), [texts[0], texts[1]])


class SamplesCliTests(TempHome):
    def setUp(self):
        super().setUp()
        self.fake_home = make_fake_home(self)
        patcher = mock.patch.object(Path, "home", return_value=self.fake_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_requires_initialised_store(self):
        code, out, err = run_cli("samples")
        self.assertEqual(code, 2)
        self.assertIn("Run: soundslikeme setup", err)

    def test_prints_chat_samples_section(self):
        self.assertEqual(run_cli("setup", "--yes")[0], 0)
        code, out, err = run_cli("samples")
        self.assertEqual(code, 0, err)
        self.assertTrue(out.startswith("## Chat samples\n"))
        self.assertNotIn("## Posts", out)

    def test_limit_must_be_positive(self):
        self.assertEqual(run_cli("setup", "--yes")[0], 0)
        code, _, err = run_cli("samples", "--limit", "0")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_samples_come_from_prompts_file(self):
        store = Store()
        write_json(store.extraction_report, {})
        write_jsonl(store.prompts, [
            {"source": "codex", "text": long_text(1), "timestamp": "2026-01-01T00:00:00Z"},
            {"source": "codex", "text": long_text(2), "timestamp": "2026-02-01T00:00:00Z"},
        ])
        code, out, _ = run_cli("samples", "--limit", "1")
        self.assertEqual(code, 0)
        self.assertIn("> message 2 ", out)
        self.assertNotIn("> message 1 ", out)


if __name__ == "__main__":
    unittest.main()
