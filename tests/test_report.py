from __future__ import annotations

from pathlib import Path

from soundslikeme import corrections, drafts, rules, stats
from soundslikeme.store import Store, write_json, write_jsonl

from .helpers import TempHome, run_cli

START = "<!-- soundslikeme:learned-rules:start -->"
END = "<!-- soundslikeme:learned-rules:end -->"

CHAT_SECRET = "zebra-chat-sentence-never-exported"
POST_SECRET = "walrus-post-sentence-never-exported"

HEADINGS = [
    "What was read",
    "What was skipped",
    "What was redacted",
    "Your posts",
    "What the skill can load",
    "Fixes per post",
    "Learned rules",
]


def _report() -> dict:
    return {
        "sources": {
            "claude_code": {"files": 3, "read": 120, "kept": 80},
            "codex": {"files": 1, "read": 10, "kept": 4},
        },
        "skipped": {"too_long": 5, "non_english": 7},
        "redacted": {"api_key": 2, "email": 1},
        "kept_total": 84,
    }


def _store(extraction: dict = None) -> Store:
    store = Store()
    write_json(store.extraction_report, _report() if extraction is None else extraction)
    return store


def _post(post_id: str, platform: str, text: str, status: str) -> dict:
    row = {"id": post_id, "platform": platform, "text": text, "date": "2026-11-01",
           "url": None, "status": status}
    return row


def _add_posts(store: Store) -> None:
    write_jsonl(store.posts, [
        _post("p1", "linkedin", POST_SECRET + " one", "confirmed"),
        _post("p2", "linkedin", "second", "pending"),
        _post("p3", "x", "third", "rejected"),
        _post("p4", "x", "fourth", "confirmed"),
    ])


def _write_prompts(store: Store) -> None:
    store.prompts.parent.mkdir(parents=True, exist_ok=True)
    write_jsonl(store.prompts, [
        {"source": "claude_code", "text": CHAT_SECRET + " Short one. Another sentence here; ok!",
         "timestamp": "2026-10-01T00:00:00Z"},
        {"source": "claude_code", "text": "Quick question? Yes, lol.", "timestamp": "2026-10-02T00:00:00Z"},
    ])


class ShowTests(TempHome):
    def test_sections_appear_in_order(self):
        store = _store()
        _add_posts(store)
        rules.add(store, "too-formal", "Use short sentences.")
        code, out, _ = run_cli("show")
        self.assertEqual(code, 0)
        positions = [out.index(heading) for heading in HEADINGS]
        self.assertEqual(positions, sorted(positions))

    def test_skipped_non_english_count_is_shown(self):
        _store()
        code, out, _ = run_cli("show")
        self.assertEqual(code, 0)
        self.assertIn("non_english: 7", out)
        self.assertIn("too_long: 5", out)

    def test_read_section_lists_each_source(self):
        _store()
        _, out, _ = run_cli("show")
        self.assertIn("claude_code", out)
        self.assertIn("120", out)

    def test_fixes_per_post_average_is_over_last_five_drafts(self):
        store = _store()
        for n in range(1, 8):
            draft_id = drafts.save(store, "Draft %d text." % n, "linkedin")
            for k in range(n):
                corrections.add(store, draft_id, "Before %d-%d." % (n, k), "After %d-%d." % (n, k))
        code, out, _ = run_cli("show")
        self.assertEqual(code, 0)
        fixes_section = out[out.index("Fixes per post"):]
        self.assertIn("average", fixes_section.lower())
        self.assertIn("5.0", fixes_section)
        # Drafts 3..7 have 3..7 fixes; the all-drafts average (4.0) must not be shown.
        self.assertNotIn("4.0", fixes_section)

    def test_rules_are_listed(self):
        store = _store()
        rules.add(store, "too-formal", "Use short sentences.", avoid="Furthermore")
        _, out, _ = run_cli("show")
        self.assertIn("Use short sentences.", out)

    def test_post_counts_per_platform_and_status(self):
        store = _store()
        _add_posts(store)
        _, out, _ = run_cli("show")
        self.assertIn("linkedin", out)
        self.assertIn("confirmed 1, pending 1, rejected 0", out)
        self.assertIn("x: confirmed 1, pending 0, rejected 1", out)

    def test_missing_optional_files_show_none_yet(self):
        _store()
        code, out, err = run_cli("show")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("none yet", out)

    def test_uninitialised_store_exits_2(self):
        code, out, err = run_cli("show")
        self.assertEqual(code, 2)
        self.assertIn("soundslikeme isn't set up yet. Run: soundslikeme setup", err)


class ExportTests(TempHome):
    def test_export_is_at_most_4000_characters_and_keeps_rules(self):
        store = _store()
        store.profile.write_text("I write plainly. " * 700, encoding="utf-8")
        rules.add(store, "too-formal", "Use short sentences.", avoid="Furthermore")
        self.assertGreater(len(store.profile.read_text(encoding="utf-8")), 10000)
        code, out, _ = run_cli("export")
        self.assertEqual(code, 0)
        self.assertLessEqual(len(out), 4000)
        self.assertIn("Use short sentences.", out)

    def test_export_strips_profile_markers(self):
        store = _store()
        store.profile.write_text("About me.\n", encoding="utf-8")
        rules.add(store, "too-formal", "Use short sentences.")
        _, out, _ = run_cli("export")
        self.assertNotIn(START, out)
        self.assertNotIn(END, out)
        self.assertIn("About me.", out)
        self.assertEqual(out.count("Use short sentences."), 1)

    def test_malformed_markers_are_stripped_and_do_not_crash(self):
        store = _store()
        store.profile.write_text("Intro line.\n%s\nLeftover text.\n" % START, encoding="utf-8")
        code, out, err = run_cli("export")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertNotIn(START, out)
        self.assertNotIn(END, out)
        self.assertIn("Intro line.", out)
        self.assertIn("Leftover text.", out)

    def test_export_has_no_chat_or_post_text(self):
        store = _store()
        _write_prompts(store)
        _add_posts(store)
        stats.build(store)
        _, out, _ = run_cli("export")
        self.assertNotIn(CHAT_SECRET, out)
        self.assertNotIn(POST_SECRET, out)

    def test_export_includes_stats_numbers(self):
        store = _store()
        _write_prompts(store)
        stats.build(store)
        _, out, _ = run_cli("export")
        self.assertIn("p50", out)
        self.assertIn("p90", out)
        self.assertIn("lol", out)

    def test_many_long_rules_and_long_profile_keep_whole_lines(self):
        store = _store()
        _write_prompts(store)
        stats.build(store)
        store.profile.write_text("I write plainly. " * 700, encoding="utf-8")
        for n in range(60):
            rules.add(store, "kind-%d" % n, ("Rule %d. " % n) + "Keep it short and concrete. " * 6)
        code, out, _ = run_cli("export")
        self.assertEqual(code, 0)
        self.assertLessEqual(len(out), 4000)
        self.assertTrue(out.endswith("\n"))
        kept_lines = [line for line in out.split("\n") if line.startswith("- Rule ")]
        self.assertGreater(len(kept_lines), 0)
        for line in kept_lines:
            self.assertTrue(line.endswith("concrete."), line)
        omitted = 60 - len(kept_lines)
        self.assertGreater(omitted, 0)
        self.assertIn("(%d more rules omitted)" % omitted, out)
        self.assertIn("(profile trimmed)", out)
        self.assertNotIn("none yet", out)

    def test_missing_stats_and_profile_show_none_yet(self):
        _store()
        code, out, err = run_cli("export")
        self.assertEqual(code, 0)
        self.assertEqual(err, "")
        self.assertIn("none yet", out)

    def test_out_flag_writes_file(self):
        store = _store()
        rules.add(store, "too-formal", "Use short sentences.")
        target = Path(self.home) / "voice.md"
        code, out, _ = run_cli("export", "--out", str(target))
        self.assertEqual(code, 0)
        self.assertTrue(target.is_file())
        self.assertIn("Use short sentences.", target.read_text(encoding="utf-8"))
        self.assertNotIn("Use short sentences.", out)

    def test_uninitialised_store_exits_2(self):
        code, _, err = run_cli("export")
        self.assertEqual(code, 2)
        self.assertIn("soundslikeme isn't set up yet", err)
