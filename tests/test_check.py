from __future__ import annotations

import json
import unittest
from typing import Any, Dict, List, Optional

from soundslikeme import check
from soundslikeme.store import Store, write_json
from tests.helpers import TempHome, run_cli


def _block(messages: int = 20, p90: int = 20, em_dash: float = 3.0, semicolon: float = 3.0,
           never_used: Optional[List[str]] = None) -> Dict[str, Any]:
    return {
        "messages": messages,
        "words": 1000,
        "sentence_len": {"p10": 4, "p50": 8, "p90": p90},
        "per_1k_words": {"em_dash": em_dash, "semicolon": semicolon},
        "never_used": never_used or [],
    }


def _stats(chat: Optional[Dict[str, Any]] = None, platforms: Optional[Dict[str, Any]] = None,
           humor: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "version": 1,
        "chat": chat or _block(),
        "platforms": platforms or {},
        "humor": humor or {"all": {"posts_annotated": 0, "jokes_per_post_mean": 0.0,
                                   "jokes_per_post_max": 0, "positions": {}}},
    }


def _words(n: int) -> str:
    return " ".join(["word"] * n) + "."


NOTE = "Not enough of your writing yet to check habits. Import and confirm a few posts."


def _reasons(flags: List[check.Flag]) -> List[str]:
    return [f.reason for f in flags]


class EmDashSemicolonTests(unittest.TestCase):
    def test_em_dash_flagged_when_user_rarely_uses_it(self):
        stats = _stats(chat=_block(em_dash=0.0))
        flags = check.check("It works — mostly.", stats, [], "linkedin")
        self.assertEqual(_reasons(flags), ["em_dash"])
        self.assertEqual(flags[0].sentence, "It works — mostly.")

    def test_em_dash_not_flagged_when_user_uses_it(self):
        stats = _stats(chat=_block(em_dash=3.0))
        self.assertEqual(check.check("It works — mostly.", stats, [], "linkedin"), [])

    def test_semicolon_flagged_when_user_rarely_uses_it(self):
        stats = _stats(chat=_block(semicolon=0.0))
        flags = check.check("It works; mostly.", stats, [], "linkedin")
        self.assertEqual(_reasons(flags), ["semicolon"])

    def test_semicolon_not_flagged_when_user_uses_it(self):
        stats = _stats(chat=_block(semicolon=3.0))
        self.assertEqual(check.check("It works; mostly.", stats, [], "linkedin"), [])


class AiPhraseTests(unittest.TestCase):
    def test_delve_flagged_only_when_user_never_uses_it(self):
        text = "Let us Delve into it."
        flags = check.check(text, _stats(chat=_block(never_used=["delve"])), [], "x")
        self.assertIn("ai_phrase:delve", _reasons(flags))
        flags = check.check(text, _stats(chat=_block(never_used=[])), [], "x")
        self.assertNotIn("ai_phrase:delve", _reasons(flags))

    def test_phrase_match_is_case_insensitive(self):
        stats = _stats(chat=_block(never_used=["delve"]))
        flags = check.check("DELVE deeper now.", stats, [], "x")
        self.assertIn("ai_phrase:delve", _reasons(flags))

    def test_phrase_match_is_whole_word(self):
        stats = _stats(chat=_block(never_used=["delve"]))
        flags = check.check("Delved into it yesterday.", stats, [], "x")
        self.assertNotIn("ai_phrase:delve", _reasons(flags))


class LengthTests(unittest.TestCase):
    def test_sentence_flagged_above_1_5_times_p90(self):
        stats = _stats(chat=_block(p90=10))
        # 1.5 x 10 = 15: 15 words is fine, 16 is flagged.
        self.assertEqual(check.check(_words(15), stats, [], "x"), [])
        self.assertEqual(_reasons(check.check(_words(16), stats, [], "x")), ["length"])

    def test_short_sentence_never_flagged_for_length(self):
        stats = _stats(chat=_block(p90=4))
        self.assertEqual(check.check(_words(12), stats, [], "x"), [])


class RuleTests(unittest.TestCase):
    def test_active_rule_avoid_phrase_flagged_with_rule_number(self):
        rules = [{"n": 1, "kind": "phrase", "text": "No conclusions.", "avoid": "in conclusion",
                  "status": "active"}]
        flags = check.check("In conclusion, we ship.", _stats(), rules, "x")
        self.assertEqual(_reasons(flags), ["rule:1"])

    def test_rule_without_avoid_phrase_is_ignored(self):
        rules = [{"n": 2, "kind": "tone", "text": "Be brief.", "avoid": None, "status": "active"}]
        self.assertEqual(check.check("In conclusion, we ship.", _stats(), rules, "x"), [])


class HumorTests(unittest.TestCase):
    def _humor(self, annotated: int, max_jokes: int) -> Dict[str, Any]:
        summary = {"posts_annotated": annotated, "jokes_per_post_mean": 1.0,
                   "jokes_per_post_max": max_jokes, "positions": {}}
        return {"all": summary}

    def test_humor_over_needs_three_annotated_posts(self):
        stats = _stats(humor=self._humor(annotated=2, max_jokes=2))
        self.assertEqual(check.check("Fine.", stats, [], "x", jokes=5), [])

    def test_humor_over_flagged_when_jokes_exceed_max(self):
        stats = _stats(humor=self._humor(annotated=3, max_jokes=2))
        flags = check.check("Fine.", stats, [], "x", jokes=5)
        self.assertEqual(len(flags), 1)
        self.assertEqual((flags[0].index, flags[0].sentence, flags[0].reason),
                         (-1, "", "humor_over"))

    def test_humor_over_not_flagged_when_within_max(self):
        stats = _stats(humor=self._humor(annotated=3, max_jokes=2))
        self.assertEqual(check.check("Fine.", stats, [], "x", jokes=2), [])

    def test_humor_over_skipped_without_jokes_argument(self):
        stats = _stats(humor=self._humor(annotated=3, max_jokes=0))
        self.assertEqual(check.check("Fine.", stats, [], "x"), [])

    def test_platform_humor_summary_used_when_present(self):
        humor = {"all": self._humor(3, 9)["all"],
                 "x": self._humor(3, 1)["all"]}
        stats = _stats(humor=humor)
        flags = check.check("Fine.", stats, [], "x", jokes=3)
        self.assertEqual(_reasons(flags), ["humor_over"])


class ReferenceBlockTests(unittest.TestCase):
    def test_platform_block_used_when_it_has_five_or_more_messages(self):
        stats = _stats(chat=_block(em_dash=3.0),
                       platforms={"linkedin": _block(messages=5, em_dash=0.0)})
        flags = check.check("It works — mostly.", stats, [], "linkedin")
        self.assertEqual(_reasons(flags), ["em_dash"])

    def test_falls_back_to_chat_when_platform_block_is_thin(self):
        stats = _stats(chat=_block(em_dash=3.0),
                       platforms={"linkedin": _block(messages=4, em_dash=0.0)})
        self.assertEqual(check.check("It works — mostly.", stats, [], "linkedin"), [])

    def test_falls_back_to_chat_when_platform_missing(self):
        stats = _stats(chat=_block(em_dash=0.0))
        flags = check.check("It works — mostly.", stats, [], "medium")
        self.assertEqual(_reasons(flags), ["em_dash"])


class CliTests(TempHome):
    def _init(self, with_stats: bool = True) -> Store:
        store = Store()
        write_json(store.extraction_report, {})
        if with_stats:
            write_json(store.stats, _stats(chat=_block(em_dash=0.0)))
        return store

    def test_not_initialised_exits_2(self):
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="A — b.")
        self.assertEqual(code, 2)
        self.assertIn("soundslikeme isn't set up yet", err)

    def test_missing_stats_exits_1_with_hint(self):
        self._init(with_stats=False)
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="A — b.")
        self.assertEqual(code, 1)
        self.assertIn("Run: soundslikeme stats", err)

    def test_human_output_lists_flags_and_exits_0(self):
        self._init()
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="It works — mostly.")
        self.assertEqual(code, 0)
        self.assertIn("sentence 1: em_dash: It works — mostly.", out)

    def test_clean_draft_exits_0_with_no_flags(self):
        self._init()
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="It works fine.")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "No flags.")

    def test_no_flags_message_not_printed_when_note_is(self):
        self._init(with_stats=False)
        write_json(Store().stats, _stats(chat=_block(messages=0)))
        code, out, err = run_cli("check", "-", "--platform", "x", stdin="It works fine.")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), NOTE)

    def test_json_output_is_flag_list(self):
        self._init()
        code, out, err = run_cli("check", "-", "--platform", "x", "--json",
                                 stdin="It works — mostly.")
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data, {"flags": [{"index": 0, "sentence": "It works — mostly.",
                                           "reason": "em_dash"}], "note": None})

    def test_file_argument_is_read(self):
        self._init()
        path = self.home / "draft.txt"
        path.write_text("It works — mostly.", encoding="utf-8")
        code, out, err = run_cli("check", str(path), "--platform", "x", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)["flags"]), 1)

    def test_missing_file_exits_1(self):
        self._init()
        code, out, err = run_cli("check", str(self.home / "nope.txt"), "--platform", "x")
        self.assertEqual(code, 1)



class NoEvidenceTests(unittest.TestCase):
    """A posts-only user with no chat messages has no evidence for habit flags."""

    def _stats(self):
        return _stats(chat=_block(messages=0, em_dash=0.0, semicolon=0.0,
                                  never_used=["delve"]))

    def test_habit_flags_skipped_without_evidence(self):
        text = "We delve into it — fine; ok."
        self.assertEqual(check.check(text, self._stats(), [], "linkedin"), [])

    def test_rule_and_humor_flags_still_apply_without_evidence(self):
        rules = [{"n": 3, "avoid": "fine", "status": "active"}]
        stats = self._stats()
        stats["humor"] = {"all": {"posts_annotated": 3, "jokes_per_post_max": 0}}
        flags = check.check("It is fine.", stats, rules, "linkedin", jokes=2)
        self.assertEqual(_reasons(flags), ["humor_over", "rule:3"])

    def test_habit_flags_still_apply_with_evidence(self):
        stats = _stats(chat=_block(messages=1, em_dash=0.0, semicolon=0.0, never_used=["delve"]))
        flags = check.check("We delve into it — fine; ok.", stats, [], "linkedin")
        self.assertEqual(sorted(_reasons(flags)),
                         ["ai_phrase:delve", "em_dash", "semicolon"])

    def test_human_output_prints_note_and_no_habit_flags(self):
        write_json(Store().extraction_report, {})
        write_json(Store().stats, self._stats())
        code, out, err = run_cli("check", "-", "--platform", "linkedin", stdin="It works — mostly.")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), NOTE)

    def test_json_output_has_note_and_no_habit_flags(self):
        write_json(Store().extraction_report, {})
        write_json(Store().stats, self._stats())
        code, out, err = run_cli("check", "-", "--platform", "linkedin", "--json",
                                 stdin="It works — mostly.")
        self.assertEqual(code, 0, err)
        data = json.loads(out)
        self.assertEqual(data["flags"], [])
        self.assertEqual(data["note"], NOTE)

    def test_json_note_is_null_when_there_is_evidence(self):
        write_json(Store().extraction_report, {})
        write_json(Store().stats, _stats(chat=_block(em_dash=0.0)))
        code, out, _ = run_cli("check", "-", "--platform", "x", "--json", stdin="It works — mostly.")
        data = json.loads(out)
        self.assertIsNone(data["note"])
        self.assertEqual(data["flags"][0]["reason"], "em_dash")


class FinalWaveCheckTests(TempHome):
    def test_human_label_says_sentence(self):
        write_json(Store().extraction_report, {})
        write_json(Store().stats, _stats(chat=_block(em_dash=0.0)))
        code, out, _ = run_cli("check", "-", "--platform", "x", stdin="Fine. It works — mostly.")
        self.assertEqual(code, 0)
        self.assertIn("sentence 2: em_dash:", out)
        self.assertNotIn("line ", out)


if __name__ == "__main__":
    unittest.main()
