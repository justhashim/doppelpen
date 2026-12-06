from __future__ import annotations

import json
import unittest

from doppelpen import posts
from doppelpen.importers import make_post
from doppelpen.store import Store, read_json, read_jsonl, write_json
from tests.helpers import TempHome, run_cli


class ChatPlatformTests(TempHome):
    def setUp(self):
        super().setUp()
        store = Store()
        store.extraction_report.parent.mkdir(parents=True, exist_ok=True)
        write_json(store.extraction_report, {})
        self.store = store

    def test_import_chat_messages_from_stdin(self):
        code, out, err = run_cli("import", "-", "--platform", "chat",
                                 stdin="sm kinda late...\n---\nwe're here")
        self.assertEqual(code, 0, err)
        self.assertIn("Added 2 posts", out)
        rows = read_jsonl(self.store.posts)
        self.assertEqual({row["platform"] for row in rows}, {"chat"})

    def test_samples_include_confirmed_chat_messages(self):
        post = make_post("chat", "sm kinda late...", origin="paste")
        posts.add_pending(self.store, [post])
        posts.set_status(self.store, [post.id], posts.CONFIRMED)
        code, out, err = run_cli("samples", "--platform", "chat")
        self.assertEqual(code, 0, err)
        self.assertIn("## Posts (chat)", out)
        self.assertIn("> sm kinda late...", out)

    def test_draft_save_accepts_chat(self):
        code, out, err = run_cli("draft", "save", "--platform", "chat", "-",
                                 stdin="sm kinda late...")
        self.assertEqual(code, 0, err)
        rows = read_jsonl(self.store.drafts_index)
        self.assertEqual(rows[0]["platform"], "chat")

    def _write_chat_stats(self):
        write_json(self.store.stats, {
            "version": 1, "chat": {"messages": 20, "words": 1000,
                "sentence_len": {"p90": 4},
                "per_1k_words": {"em_dash": 0, "semicolon": 0},
                "never_used": ["delve"]},
            "platforms": {}, "humor": {"all": {"posts_annotated": 0}},
        })

    def _check_chat(self, text):
        code, out, err = run_cli("check", "-", "--platform", "chat", "--json", stdin=text)
        self.assertEqual(code, 0, err)
        return json.loads(out)["flags"]

    def test_check_allows_chat_register_but_flags_hashtags(self):
        self._write_chat_stats()
        style = "sm kinda late... we're outside now and honestly it's been a long day"
        self.assertEqual(self._check_chat(style), [])
        flags = self._check_chat(style + " #weekend")
        self.assertEqual([flag["reason"] for flag in flags], ["hashtag"])

    def test_check_ignores_url_fragments_and_numbers(self):
        self._write_chat_stats()
        self.assertEqual(self._check_chat(
            "if anyone wants it, here's the link https://example.com/page#setup"), [])
        self.assertEqual(self._check_chat(
            "fixed in issue #12 and it's #1 on the list now"), [])

    def test_humor_accepts_confirmed_chat_message(self):
        post = make_post("chat", "that was funny lol", origin="paste")
        posts.add_pending(self.store, [post])
        posts.set_status(self.store, [post.id], posts.CONFIRMED)
        code, out, err = run_cli("humor", post.id, "--jokes", "1", "--where", "last")
        self.assertEqual(code, 0, err)
        self.assertIn("Recorded 1 joke", out)
        self.assertEqual(read_json(self.store.stats)["humor"]["chat"]["posts_annotated"], 1)


if __name__ == "__main__":
    unittest.main()
