from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from soundslikeme import sources
from soundslikeme.sources import cursor, gemini

FIX = Path(__file__).parent / "fixtures" / "gemini"


class GeminiTests(unittest.TestCase):
    def test_logs_json_user_only(self):
        msgs = list(gemini.read(FIX / "logs.json"))
        self.assertEqual([m.text for m in msgs], ["can you rename this helper, it reads badly", "ok ship it"])
        self.assertEqual(msgs[0].source, "gemini")
        self.assertEqual(msgs[0].session, "g-1")
        self.assertEqual(msgs[0].timestamp, "2026-02-01T09:00:00.000Z")

    def test_chat_file_user_only(self):
        msgs = list(gemini.read(FIX / "chat.json"))
        self.assertEqual([m.text for m in msgs],
                         ["why is the build slow\nit was fine yesterday", "try clearing it"])
        self.assertEqual(msgs[0].session, "g-2")

    def test_corrupt_or_odd_files_yield_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            for name, body in (("a.json", '[{"type": "user", "mess'), ("b.json", '"str"'),
                               ("c.json", '{"messages": 5}'), ("d.json", "[1, null]")):
                p = Path(d) / name
                p.write_text(body)
                self.assertEqual(list(gemini.read(p)), [], name)
            self.assertEqual(list(gemini.read(Path(d) / "missing.json")), [])

    def test_deeply_nested_json_yields_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "logs.json"
            p.write_text("[" * 100000)
            self.assertEqual(list(gemini.read(p)), [])

    def test_find(self):
        with tempfile.TemporaryDirectory() as d:
            proj = Path(d) / ".gemini" / "tmp" / "abc"
            (proj / "chats").mkdir(parents=True)
            (proj / "logs.json").write_text("[]")
            (proj / "chats" / "s.json").write_text("{}")
            self.assertEqual(gemini.find(Path(d)), [proj / "logs.json", proj / "chats" / "s.json"])
            self.assertEqual(gemini.find(Path(d) / "nope"), [])


def _make_db(path: Path, rows) -> None:
    conn = sqlite3.connect(str(path))
    conn.execute("CREATE TABLE cursorDiskKV (key TEXT UNIQUE ON CONFLICT REPLACE, value BLOB)")
    conn.executemany("INSERT INTO cursorDiskKV VALUES (?, ?)", rows)
    conn.commit()
    conn.close()


class CursorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        base = Path(cls._tmp.name)
        cls.db = base / "state.vscdb"
        _make_db(cls.db, [
            ("bubbleId:chat1:b1", json.dumps({"type": 1, "text": "make the tests less flaky", "createdAt": "2026-03-01T08:00:00.000Z"})),
            ("bubbleId:chat1:b2", json.dumps({"type": 2, "text": "Done, I added retries."})),
            ("bubbleId:chat1:b3", json.dumps({"type": 1, "text": "   "})),
            ("bubbleId:chat2:b1", json.dumps({"type": 1, "text": "what does this regex do"}).encode()),
            ("bubbleId:chat2:b2", "not json"),
            ("composerData:chat1", json.dumps({"type": 1, "text": "not a bubble"})),
        ])
        cls.no_table = base / "empty.vscdb"
        sqlite3.connect(str(cls.no_table)).close()

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_user_bubbles_only(self):
        msgs = sorted(cursor.read(self.db), key=lambda m: m.text)
        self.assertEqual([m.text for m in msgs], ["make the tests less flaky", "what does this regex do"])
        self.assertEqual([m.session for m in msgs], ["chat1", "chat2"])
        self.assertEqual(msgs[0].timestamp, "2026-03-01T08:00:00.000Z")
        self.assertEqual(msgs[0].source, "cursor")

    def test_deeply_nested_row_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "s.vscdb"
            _make_db(db, [("bubbleId:c:1", "[" * 100000),
                          ("bubbleId:c:2", json.dumps({"type": 1, "text": "still here"}))])
            self.assertEqual([m.text for m in cursor.read(db)], ["still here"])

    def test_missing_table_or_file_yields_nothing(self):
        self.assertEqual(list(cursor.read(self.no_table)), [])
        self.assertEqual(list(cursor.read(self.db.parent / "nope.vscdb")), [])

    def test_read_is_read_only(self):
        before = self.db.read_bytes()
        list(cursor.read(self.db))
        self.assertEqual(self.db.read_bytes(), before)

    def test_find_checks_linux_and_macos(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            self.assertEqual(cursor.find(home), [])
            linux = home / ".config/Cursor/User/globalStorage/state.vscdb"
            mac = home / "Library/Application Support/Cursor/User/globalStorage/state.vscdb"
            for p in (linux, mac):
                p.parent.mkdir(parents=True)
                p.write_bytes(b"")
            self.assertEqual(cursor.find(home), [linux, mac])


class RegistryTests(unittest.TestCase):
    def test_registered(self):
        self.assertIs(sources.SOURCES["gemini"], gemini)
        self.assertIs(sources.SOURCES["cursor"], cursor)


if __name__ == "__main__":
    unittest.main()
