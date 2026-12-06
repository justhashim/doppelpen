from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from doppelpen.store import NotInitialised, Store, home, read_json, read_jsonl, write_json, write_jsonl, append_jsonl
from tests.helpers import TempHome


class TestHome(TempHome):
    def test_home_respects_env(self):
        self.assertEqual(home(), self.home)
        self.assertEqual(Store().root, self.home)

    def test_home_defaults_to_dot_dir(self):
        os.environ.pop("DOPPELPEN_HOME", None)
        self.assertEqual(home(), Path.home() / ".doppelpen")

    def test_home_env_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.dict(os.environ, {"DOPPELPEN_HOME": tmp}, clear=True):
                self.assertEqual(home(), Path(tmp))

    def test_store_paths(self):
        s = Store(self.home)
        self.assertEqual(s.prompts, self.home / "samples" / "prompts.jsonl")
        self.assertEqual(s.extraction_report, self.home / "samples" / "extraction_report.json")
        self.assertEqual(s.posts, self.home / "writing" / "posts.jsonl")
        self.assertEqual(s.drafts_index, self.home / "drafts" / "index.jsonl")
        self.assertEqual(s.share_dir, self.home / "share")


class TestInitialised(TempHome):
    def test_not_initialised_until_extraction_report_exists(self):
        s = Store(self.home)
        self.assertFalse(s.is_initialised())
        with self.assertRaises(NotInitialised):
            s.require_init()
        write_json(s.extraction_report, {"ok": True})
        self.assertTrue(s.is_initialised())
        s.require_init()  # no raise


class TestJsonl(TempHome):
    def test_read_jsonl_skips_bad_lines(self):
        p = self.home / "x.jsonl"
        p.write_text('{"a":1}\n{bad\n{"a":2}', encoding="utf-8")
        self.assertEqual(read_jsonl(p), [{"a": 1}, {"a": 2}])

    def test_jsonl_round_trips_unicode_line_separators(self):
        # json.dumps(ensure_ascii=False) writes these raw inside strings;
        # they must not be treated as line breaks.
        p = self.home / "sep.jsonl"
        rows = [{"t": "a b"}, {"t": "c d"}, {"t": "e\u0085f"}]
        write_jsonl(p, rows[:2])
        append_jsonl(p, rows[2])
        self.assertEqual(read_jsonl(p), rows)

    def test_read_jsonl_missing_file_is_empty(self):
        self.assertEqual(read_jsonl(self.home / "nope.jsonl"), [])

    def test_write_and_append_jsonl_create_dirs(self):
        p = self.home / "deep" / "dir" / "x.jsonl"
        write_jsonl(p, [{"a": 1}])
        append_jsonl(p, {"a": 2})
        self.assertEqual(read_jsonl(p), [{"a": 1}, {"a": 2}])


class TestJson(TempHome):
    def test_write_json_is_atomic_and_creates_dirs(self):
        p = self.home / "a" / "b" / "stats.json"
        write_json(p, {"n": 1})
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"n": 1})
        write_json(p, {"n": 2})
        self.assertEqual(json.loads(p.read_text(encoding="utf-8")), {"n": 2})
        # no temp files left behind
        self.assertEqual([f.name for f in p.parent.iterdir()], ["stats.json"])

    def test_read_json_default_on_missing_or_bad(self):
        self.assertEqual(read_json(self.home / "missing.json", {"d": 1}), {"d": 1})
        bad = self.home / "bad.json"
        bad.write_text("{nope", encoding="utf-8")
        self.assertEqual(read_json(bad, []), [])
