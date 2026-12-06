from __future__ import annotations

from soundslikeme import corrections, drafts, rules
from soundslikeme.errors import UserError
from soundslikeme.store import Store, read_jsonl, write_json

from .helpers import TempHome, run_cli

START = "<!-- soundslikeme:learned-rules:start -->"
END = "<!-- soundslikeme:learned-rules:end -->"


def _store() -> Store:
    store = Store()
    write_json(store.extraction_report, {})
    return store


def _correct(store: Store, index: int, kind: str = "too-formal") -> None:
    draft_id = drafts.save(store, "Some draft text here.", "linkedin")
    corrections.add(store, draft_id, "Before %d." % index, "After %d." % index,
                    note="note %d" % index, kind=kind, origin="chat")


class TestPending(TempHome):
    def test_one_correction_is_not_pending(self):
        store = _store()
        _correct(store, 1)
        self.assertEqual(rules.pending(store), [])

    def test_two_corrections_are_pending_with_examples(self):
        store = _store()
        _correct(store, 1)
        _correct(store, 2)
        found = rules.pending(store)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["kind"], "too-formal")
        self.assertEqual(found[0]["count"], 2)
        self.assertEqual(len(found[0]["examples"]), 2)
        self.assertEqual(set(found[0]["examples"][0]), {"before", "after", "note"})

    def test_examples_capped_at_three(self):
        store = _store()
        for i in range(1, 5):
            _correct(store, i)
        found = rules.pending(store)
        self.assertEqual(found[0]["count"], 4)
        self.assertEqual(len(found[0]["examples"]), 3)

    def test_empty_kind_is_never_pending(self):
        store = _store()
        _correct(store, 1, kind="")
        _correct(store, 2, kind="")
        self.assertEqual(rules.pending(store), [])

    def test_threshold_is_configurable(self):
        store = _store()
        _correct(store, 1)
        self.assertEqual(len(rules.pending(store, threshold=1)), 1)

    def test_add_removes_kind_from_pending(self):
        store = _store()
        _correct(store, 1)
        _correct(store, 2)
        rules.add(store, "too-formal", "Use contractions.")
        self.assertEqual(rules.pending(store), [])

    def test_decline_is_never_pending_again(self):
        store = _store()
        _correct(store, 1)
        _correct(store, 2)
        rules.decline(store, "too-formal")
        _correct(store, 3)
        self.assertEqual(rules.pending(store), [])
        self.assertEqual(rules.active(store), [])


class TestRules(TempHome):
    def test_add_stores_row_with_sources_as_correction_indexes(self):
        store = _store()
        _correct(store, 1, kind="other")
        _correct(store, 2, kind="too-formal")
        _correct(store, 3, kind="too-formal")
        row = rules.add(store, "too-formal", "Use contractions.", avoid="furthermore")
        self.assertEqual(row["n"], 1)
        self.assertEqual(row["status"], "active")
        self.assertEqual(row["sources"], [1, 2])
        self.assertEqual(row["avoid"], "furthermore")
        self.assertEqual(read_jsonl(store.rules), [row])

    def test_numbers_are_stable_and_increase(self):
        store = _store()
        first = rules.add(store, "a", "Rule A.")
        rules.decline(store, "b")
        third = rules.add(store, "c", "Rule C.")
        self.assertEqual((first["n"], third["n"]), (1, 3))

    def test_add_existing_kind_is_user_error(self):
        store = _store()
        rules.add(store, "too-formal", "Use contractions.")
        with self.assertRaises(UserError):
            rules.add(store, "too-formal", "Another text.")

    def test_decline_existing_kind_is_user_error(self):
        store = _store()
        rules.decline(store, "too-formal")
        with self.assertRaises(UserError):
            rules.decline(store, "too-formal")

    def test_rm_drops_rule_from_profile_block(self):
        store = _store()
        rules.add(store, "too-formal", "Use contractions.")
        rules.add(store, "padding", "Cut filler words.")
        rules.remove(store, 1)
        self.assertEqual([r["text"] for r in rules.active(store)], ["Cut filler words."])
        text = store.profile.read_text(encoding="utf-8")
        self.assertNotIn("Use contractions.", text)
        self.assertIn("2. Cut filler words.", text)

    def test_rm_unknown_or_removed_is_user_error(self):
        store = _store()
        with self.assertRaises(UserError):
            rules.remove(store, 9)
        rules.add(store, "too-formal", "Use contractions.")
        rules.remove(store, 1)
        with self.assertRaises(UserError):
            rules.remove(store, 1)

    def test_render_preserves_profile_text_outside_markers(self):
        store = _store()
        store.profile.write_text("# Voice\n\nShort sentences.\n\n%s\nold\n%s\n\n## Notes\nKeep me.\n"
                                 % (START, END), encoding="utf-8")
        rules.add(store, "too-formal", "Use contractions.")
        text = store.profile.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Voice\n\nShort sentences.\n\n" + START))
        self.assertIn("## Notes\nKeep me.\n", text)
        self.assertNotIn("old", text)
        self.assertEqual(text.count(START), 1)
        self.assertEqual(text.count(END), 1)

    def test_render_appends_block_when_markers_absent(self):
        store = _store()
        store.profile.write_text("# Voice\n\nKeep me.\n", encoding="utf-8")
        rules.add(store, "too-formal", "Use contractions.")
        text = store.profile.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("# Voice\n\nKeep me.\n"))
        self.assertIn("## Learned rules", text)
        self.assertIn("1. Use contractions.", text)
        self.assertIn(END, text)

    def test_render_creates_profile_with_only_block(self):
        store = _store()
        self.assertFalse(store.profile.exists())
        rules.render_profile_block(store)
        text = store.profile.read_text(encoding="utf-8")
        self.assertIn(START, text)
        self.assertIn("## Learned rules", text)

    def test_avoid_phrase_is_rendered(self):
        store = _store()
        rules.add(store, "too-formal", "Use contractions.", avoid="furthermore")
        self.assertIn("furthermore", store.profile.read_text(encoding="utf-8"))


class TestMalformedMarkers(TempHome):
    SHAPES = {
        "start_only": "A\n%s\nB\n" % START,
        "end_only": "A\n%s\nB\n" % END,
        "end_before_start": "A\n%s\nB\n%s\n" % (END, START),
        "start_twice": "A\n%s\nB\n%s\nC\n%s\n" % (START, START, END),
        "end_twice": "A\n%s\nB\n%s\nC\n" % (START, END) + END + "\n",
    }

    def test_malformed_markers_refuse_add_and_leave_files_unchanged(self):
        for name, shape in self.SHAPES.items():
            with self.subTest(shape=name):
                store = _store()
                store.profile.write_text(shape, encoding="utf-8")
                rows_before = store.rules.exists()
                with self.assertRaises(UserError):
                    rules.add(store, "too-formal", "Use contractions.")
                self.assertEqual(store.profile.read_text(encoding="utf-8"), shape)
                self.assertEqual(store.rules.exists(), rows_before)
                store.profile.unlink()
                if store.rules.exists():
                    store.rules.unlink()

    def test_user_text_survives_repeated_add_with_stray_start(self):
        store = _store()
        store.profile.write_text("A\n%s\nB\n" % START, encoding="utf-8")
        for kind in ("one", "two"):
            with self.assertRaises(UserError):
                rules.add(store, kind, "Rule %s." % kind)
        self.assertIn("B", store.profile.read_text(encoding="utf-8"))

    def test_rm_refuses_malformed_markers(self):
        store = _store()
        rules.add(store, "too-formal", "Use contractions.")
        malformed = "%s\n## Learned rules\n1. Use contractions.\n" % START
        store.profile.write_text(malformed, encoding="utf-8")
        with self.assertRaises(UserError):
            rules.remove(store, 1)
        self.assertEqual(store.profile.read_text(encoding="utf-8"), malformed)
        self.assertEqual(rules.active(store)[0]["status"], "active")

    def test_cli_add_with_malformed_markers_exits_1(self):
        store = _store()
        store.profile.write_text("A\n%s\nB\n" % START, encoding="utf-8")
        code, _, err = run_cli("rules", "add", "--kind", "too-formal", "--text", "Use contractions.")
        self.assertEqual(code, 1)
        self.assertIn("markers", err)
        self.assertNotIn("Traceback", err)


class TestRulesCli(TempHome):
    def test_pending_lists_kind_after_two_corrections(self):
        store = _store()
        _correct(store, 1)
        _correct(store, 2)
        code, out, _ = run_cli("rules", "pending")
        self.assertEqual(code, 0)
        self.assertIn("too-formal", out)

    def test_add_list_decline_rm_flow(self):
        store = _store()
        _correct(store, 1)
        _correct(store, 2)
        self.assertEqual(run_cli("rules", "add", "--kind", "too-formal", "--text", "Use contractions.")[0], 0)
        code, out, _ = run_cli("rules", "list")
        self.assertEqual(code, 0)
        self.assertIn("Use contractions.", out)
        self.assertEqual(run_cli("rules", "decline", "--kind", "padding")[0], 0)
        self.assertEqual(run_cli("rules", "rm", "1")[0], 0)
        code, _, err = run_cli("rules", "rm", "1")
        self.assertEqual(code, 1)
        self.assertIn("rule", err)

    def test_rm_unknown_exits_1(self):
        _store()
        code, _, err = run_cli("rules", "rm", "42")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_rules_before_setup_exits_2(self):
        code, _, err = run_cli("rules", "pending")
        self.assertEqual(code, 2)
        self.assertIn("soundslikeme setup", err)
