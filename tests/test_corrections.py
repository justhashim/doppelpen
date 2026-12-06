from __future__ import annotations

import json
from datetime import datetime, timezone

from soundslikeme import corrections, drafts, posts
from soundslikeme.corrections import diff
from soundslikeme.importers import make_post
from soundslikeme.store import Store, read_jsonl, write_json

from .helpers import TempHome, run_cli

ORIG = "I shipped a thing. It is amazing. Thanks all."


def _store() -> Store:
    store = Store()
    write_json(store.extraction_report, {})
    return store


def _at(day: int) -> datetime:
    return datetime(2026, 12, day, 9, 0, tzinfo=timezone.utc)


def _confirmed_post(store: Store, platform: str, text: str, date: str):
    post = make_post(platform, text, origin="file", date=date)
    posts.add_pending(store, [post])
    posts.set_status(store, [post.id], "confirmed")
    return post


class TestDiff(TempHome):
    def test_diff_pairs_replaced_sentences(self):
        f = "I shipped a thing. It mostly works. Thanks all."
        self.assertEqual(diff(ORIG, f), [("It is amazing.", "It mostly works.")])

    def test_diff_uneven_replace_delete_insert(self):
        self.assertEqual(diff("A one. B two.", "C three. D four. E five."),
                         [("A one.", "C three."), ("B two.", "D four."), ("", "E five.")])
        self.assertEqual(diff("A one. B two.", "A one."), [("B two.", "")])
        self.assertEqual(diff("A one.", "A one. B two."), [("", "B two.")])


class TestCorrections(TempHome):
    def test_save_writes_files_and_index(self):
        store = _store()
        did = drafts.save(store, ORIG, "x", now=_at(1))
        self.assertRegex(did, r"^20261201-090000-[0-9a-f]{4}$")
        self.assertEqual((store.drafts_dir / (did + ".md")).read_text(), ORIG)
        self.assertEqual((store.drafts_dir / (did + ".orig.md")).read_text(), ORIG)
        self.assertEqual(read_jsonl(store.drafts_index),
                         [{"id": did, "platform": "x", "created": "2026-12-01T09:00:00Z"}])

    def test_save_avoids_id_collision(self):
        from unittest import mock
        store = _store()
        with mock.patch("soundslikeme.drafts.secrets.token_hex", side_effect=["aaaa", "aaaa", "bbbb"]):
            first = drafts.save(store, "First draft.", "x", now=_at(1))
            second = drafts.save(store, "Second draft.", "x", now=_at(1))
        self.assertEqual((first[-4:], second[-4:]), ("aaaa", "bbbb"))
        self.assertEqual((store.drafts_dir / (first + ".orig.md")).read_text(), "First draft.")
        self.assertEqual((store.drafts_dir / (second + ".orig.md")).read_text(), "Second draft.")
        self.assertEqual([r["id"] for r in read_jsonl(store.drafts_index)], [first, second])

    def test_learn_from_edited_draft_file(self):
        store = _store()
        did = drafts.save(store, ORIG, "x")
        (store.drafts_dir / (did + ".md")).write_text(ORIG.replace("is amazing", "mostly works"))
        self.assertEqual(corrections.learn(store, did), 1)
        rows = read_jsonl(store.corrections)
        self.assertEqual(rows[0]["origin"], "file")
        self.assertEqual((rows[0]["before"], rows[0]["after"]), ("It is amazing.", "It mostly works."))
        self.assertEqual((store.drafts_dir / (did + ".orig.md")).read_text(), ORIG)

    def test_learn_twice_no_duplicates(self):
        store = _store()
        did = drafts.save(store, ORIG, "x")
        (store.drafts_dir / (did + ".md")).write_text("I shipped a thing. It works. Thanks all.")
        self.assertEqual(corrections.learn(store, did), 1)
        self.assertEqual(corrections.learn(store, did), 0)
        self.assertEqual(corrections.learn(store, did, "I shipped a thing. It works. Thanks all.",
                                           origin="posted"), 0)
        self.assertEqual(len(read_jsonl(store.corrections)), 1)

    def test_chat_correction_records_note_and_kind(self):
        store = _store()
        did = drafts.save(store, ORIG, "x")
        row = corrections.add(store, did, "It is amazing.", "It works.", note="too hype", kind="tone")
        self.assertEqual((row["note"], row["kind"], row["origin"]), ("too hype", "tone", "chat"))
        self.assertTrue(row["created"].endswith("Z"))
        self.assertEqual(read_jsonl(store.corrections), [row])
        with self.assertRaises(ValueError):
            corrections.add(store, "nope", "a", "b")

    def test_match_posted_finds_published_version(self):
        store = _store()
        did = drafts.save(store, ORIG, "x", now=_at(1))
        post = _confirmed_post(store, "x", "I shipped a thing. It mostly works. Thanks all.", "2026-12-04")
        self.assertEqual([(m["draft_id"], m["post_id"]) for m in corrections.match_posted(store)],
                         [(did, post.id)])
        self.assertGreaterEqual(corrections.match_posted(store)[0]["ratio"], 0.5)

    def test_match_posted_ignores_other_platform_and_old_posts(self):
        store = _store()
        drafts.save(store, ORIG, "x", now=_at(1))
        text = "I shipped a thing. It mostly works. Thanks all."
        _confirmed_post(store, "linkedin", text, "2026-12-03")
        _confirmed_post(store, "x", text + " Late.", "2026-12-30")
        _confirmed_post(store, "x", text + " Early.", "2026-11-20")
        _confirmed_post(store, "x", "Completely unrelated words here.", "2026-12-03")
        self.assertEqual(corrections.match_posted(store), [])

    def test_match_posted_excludes_learned_drafts(self):
        store = _store()
        did = drafts.save(store, ORIG, "x", now=_at(1))
        post = _confirmed_post(store, "x", "I shipped a thing. It mostly works. Thanks all.", "2026-12-04")
        run_cli("posted", "--accept", "%s:%s" % (did, post.id))
        self.assertEqual(corrections.match_posted(store), [])

    def test_accepting_identical_post_marks_draft_posted(self):
        store = _store()
        did = drafts.save(store, ORIG, "x", now=_at(1))
        post = _confirmed_post(store, "x", ORIG, "2026-12-02")
        self.assertEqual(len(corrections.match_posted(store)), 1)
        code, out, _ = run_cli("posted", "--accept", "%s:%s" % (did, post.id))
        self.assertEqual(code, 0)
        self.assertEqual(read_jsonl(store.corrections), [])
        self.assertEqual(corrections.match_posted(store), [])
        self.assertEqual(corrections.fixes_per_post(store), [{"draft_id": did, "fixes": 0}])
        self.assertEqual(read_jsonl(store.drafts_index)[0]["posted_post_id"], post.id)

    def test_posted_final_marks_draft_posted(self):
        store = _store()
        did = drafts.save(store, ORIG, "x", now=_at(1))
        _confirmed_post(store, "x", ORIG, "2026-12-02")
        run_cli("posted", did, "--final", "-", stdin=ORIG)
        self.assertTrue(read_jsonl(store.drafts_index)[0]["posted"])
        self.assertEqual(corrections.match_posted(store), [])

    def test_fixes_per_post(self):
        store = _store()
        a = drafts.save(store, ORIG, "x", now=_at(1))
        b = drafts.save(store, ORIG, "x", now=_at(2))
        corrections.add(store, a, "It is amazing.", "It works.")
        corrections.add(store, a, "It is amazing.", "It mostly works.")
        corrections.add(store, a, "Thanks all.", "Cheers.")
        corrections.add(store, a, "", "Extra sentence.")
        self.assertEqual(corrections.fixes_per_post(store),
                         [{"draft_id": a, "fixes": 2}, {"draft_id": b, "fixes": 0}])


class TestCli(TempHome):
    def test_requires_setup(self):
        for args in (("draft", "save", "--platform", "x", "-"), ("correct", "d", "--before", "a", "--after", "b"),
                     ("learn", "d"), ("posted", "--auto")):
            self.assertEqual(run_cli(*args)[0], 2, args)

    def test_flow(self):
        store = _store()
        code, out, _ = run_cli("draft", "save", "--platform", "x", "-", stdin=ORIG)
        self.assertEqual(code, 0)
        did = out.strip()
        self.assertEqual(run_cli("correct", did, "--before", "It is amazing.", "--after", "It works.",
                                 "--note", "hype", "--kind", "tone")[0], 0)
        self.assertEqual(run_cli("correct", "nope", "--before", "a", "--after", "b")[0], 1)
        code, out, _ = run_cli("learn", did, "--final", "-", stdin="I shipped a thing. It works. Thanks!")
        self.assertEqual(code, 0)
        self.assertIn("1 correction", out)  # "It is amazing." pair already stored; only Thanks changed
        code, out, _ = run_cli("posted", did, "--final", "-", stdin="Totally new. Thanks!")
        self.assertEqual(code, 0)
        self.assertEqual(run_cli("posted")[0], 1)
        self.assertEqual(run_cli("posted", "--accept", "%s:zzz" % did)[0], 1)
        origins = {r["origin"] for r in read_jsonl(store.corrections)}
        self.assertEqual(origins, {"chat", "file", "posted"})
