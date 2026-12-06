from __future__ import annotations

import base64
import re
import unittest

from soundslikeme import REPO_URL, drafts, posts
from soundslikeme.importers import make_post
from soundslikeme.errors import UserError
from soundslikeme.share import card, quiz
from soundslikeme.store import Store, write_json, write_jsonl
from tests.helpers import TempHome, run_cli

PROMPT_SECRET = "quokka-chat-sentence-never-shared"


def _stats() -> dict:
    block = {
        "messages": 40, "words": 2000,
        "sentence_len": {"p10": 3, "p50": 9, "p90": 21},
        "para_len": {"p50": 2, "p90": 4},
        "per_1k_words": {"em_dash": 4.2, "semicolon": 0.0, "exclamation": 1.0,
                         "question": 3.0, "ellipsis": 0.5, "emoji": 0.0},
        "lowercase_start_ratio": 0.42,
        "top_words": [["ship", 30], ["tiny", 20], ["secretword", 15]],
        "openers": [["so", 5]],
        "slang": {"lol": 3},
        "never_used": ["delve into", "tapestry", "in today's fast-paced world",
                       "game-changer", "unlock the power", "seamless", "leverage"],
    }
    return {"version": 1, "chat": block, "platforms": {}}


def _humor() -> dict:
    return {"posts_annotated": 4, "jokes_per_post_mean": 1.5, "jokes_per_post_max": 3,
            "positions": {"opener": 1, "middle": 1, "last": 2}}


class CardRenderTests(unittest.TestCase):
    def setUp(self):
        self.html = card.render(_stats(), _humor(), ["ship", "tiny"])

    def test_approved_words_only(self):
        self.assertIn("ship", self.html)
        self.assertIn("tiny", self.html)
        self.assertNotIn("secretword", self.html)

    def test_no_external_requests(self):
        urls = re.findall(r"https?://[^\s\"'<>)]*", self.html)
        self.assertTrue(urls)
        self.assertTrue(all(u == REPO_URL for u in urls), urls)
        self.assertNotIn("<script", self.html)
        self.assertNotIn("@import", self.html)

    def test_never_used_capped_at_five(self):
        self.assertIn("delve into", self.html)
        self.assertNotIn("leverage", self.html)

    def test_never_written_has_subheading(self):
        self.assertIn("AI favourites you've never used", self.html)

    def test_pet_words_section_hidden_without_words(self):
        html = card.render(_stats(), _humor(), [])
        self.assertNotIn("Pet words", html)
        self.assertNotIn("No pet words picked yet.", html)

    def test_pet_words_section_shown_with_words(self):
        html = card.render(_stats(), _humor(), ["ship"])
        self.assertIn("Pet words", html)

    def test_humor_footnote_counts_posts_below_three(self):
        one = dict(_humor(), posts_annotated=1)
        html = card.render(_stats(), one, ["ship"])
        self.assertIn("from 1 post", html)
        self.assertNotIn("of posts end on one", html)
        two = dict(_humor(), posts_annotated=2)
        html = card.render(_stats(), two, ["ship"])
        self.assertIn("from 2 posts", html)
        self.assertNotIn("of posts end on one", html)

    def test_footer_and_size(self):
        self.assertIn("made with soundslikeme", self.html)
        self.assertIn("1080px", self.html)
        self.assertIn("1350px", self.html)

    def test_empty_stats_do_not_crash(self):
        empty = {"chat": {"messages": 0, "words": 0, "sentence_len": {"p10": 0, "p50": 0, "p90": 0},
                          "per_1k_words": {}, "lowercase_start_ratio": 0,
                          "top_words": [], "never_used": []}}
        html = card.render(empty, {}, [])
        self.assertIn("soundslikeme", html)

    def test_headline_grammar(self):
        def head(p50):
            st = _stats()
            st["chat"]["sentence_len"]["p50"] = p50
            return card.render(st, _humor(), [])
        self.assertIn('words, and you are <em>short and sharp</em>.', head(5))
        self.assertIn('word, and you are <em>short and sharp</em>.', head(1))
        self.assertIn('words, and you are <em>conversational</em>.', head(9))
        self.assertIn('words, and you are <em>long and winding</em>.', head(20))
        empty = head(0)
        self.assertIn("No sentences yet. Write a few posts first.", empty)
        self.assertNotIn("you are", empty)

    def test_escapes_words(self):
        html = card.render(_stats(), _humor(), ["<b>x</b>"])
        self.assertNotIn("<b>x</b>", html)


def _post(text: str):
    return make_post("linkedin", text, origin="file", date="2026-01-01")


class QuizRenderTests(unittest.TestCase):
    def setUp(self):
        self.real = [_post("First real post about gardens."), _post("Second real post about trains."),
                     _post("Third real post about soup.")]
        self.gen = "Generated draft about robots & <tags>."

    def test_contains_all_texts_escaped(self):
        html = quiz.render(self.real, self.gen, 1)
        for p in self.real:
            self.assertIn(p.text, html)
        self.assertIn("robots &amp; &lt;tags&gt;", html)
        self.assertIsNone(re.search(r"https?://", html))

    def test_answer_not_plain(self):
        html = quiz.render(self.real, self.gen, 1)
        buttons = re.findall(r'<button class="opt"[^>]*>.*?</button>', html, re.S)
        self.assertEqual(len(buttons), 4)
        shapes = set()
        for b in buttons:
            b = re.sub(r'<span class="tag">[A-D]</span>', '<span class="tag">X</span>', b)
            b = re.sub(r'<span class="body">.*?</span>', '<span class="body">T</span>', b, flags=re.S)
            b = re.sub(r'data-i="\d"', 'data-i="N"', b)
            shapes.add(b)
        self.assertEqual(len(shapes), 1)
        m = re.search(r'data-a="([^"]+)"', html)
        self.assertEqual(base64.b64decode(m.group(1)).decode()[:1] in "ABCD", True)

    def test_seed_is_deterministic(self):
        self.assertEqual(quiz.render(self.real, self.gen, 5), quiz.render(self.real, self.gen, 5))
        orders = {quiz.render(self.real, self.gen, s) for s in range(8)}
        self.assertGreater(len(orders), 1)

    def test_needs_three_real(self):
        with self.assertRaises(UserError):
            quiz.render(self.real[:2], self.gen, 1)


def _init(store: Store) -> None:
    store.extraction_report.parent.mkdir(parents=True, exist_ok=True)
    write_json(store.extraction_report, {})


class ShareCliTests(TempHome):
    def setUp(self):
        super().setUp()
        self.store = Store()
        _init(self.store)

    def _confirm(self, n: int):
        ids = []
        for i in range(n):
            p = _post("Confirmed post number %d about things." % i)
            posts.add_pending(self.store, [p])
            posts.set_status(self.store, [p.id], posts.CONFIRMED)
            ids.append(p.id)
        return ids

    def test_card_needs_stats(self):
        code, _, err = run_cli("card")
        self.assertEqual(code, 1)
        self.assertIn("soundslikeme stats", err)

    def test_card_writes_default_file(self):
        write_json(self.store.stats, _stats())
        write_jsonl(self.store.prompts, [{"text": PROMPT_SECRET}])
        code, out, _ = run_cli("card", "--words", "ship,tiny")
        self.assertEqual(code, 0)
        path = self.store.share_dir / "card.html"
        self.assertIn(str(path), out)
        html = path.read_text(encoding="utf-8")
        self.assertIn("ship", html)
        self.assertNotIn("secretword", html)
        self.assertNotIn(PROMPT_SECRET, html)

    def test_card_before_setup_exits_2(self):
        self.store.extraction_report.unlink()
        code, _, err = run_cli("card")
        self.assertEqual(code, 2)

    def test_quiz_writes_file(self):
        ids = self._confirm(3)
        did = drafts.save(self.store, "A generated draft.", "linkedin")
        out_file = self.home / "q.html"
        code, out, _ = run_cli("quiz", "--real", ",".join(ids), "--generated", did,
                               "--out", str(out_file), "--seed", "3")
        self.assertEqual(code, 0)
        self.assertIn("A generated draft.", out_file.read_text(encoding="utf-8"))
        self.assertIn(str(out_file), out)

    def test_quiz_redacts_real_posts_and_generated(self):
        ids = []
        for i in range(3):
            p = _post("Post %d: mail me at jane.doe@example.com about things." % i)
            posts.add_pending(self.store, [p])
            posts.set_status(self.store, [p.id], posts.CONFIRMED)
            ids.append(p.id)
        did = drafts.save(self.store, "Draft that leaks bob@example.org here.", "x")
        code, out, err = run_cli("quiz", "--real", ",".join(ids), "--generated", did)
        self.assertEqual(code, 0, err)
        page = (self.store.share_dir / "quiz.html").read_text(encoding="utf-8")
        self.assertIn("[REDACTED:email]", page)
        self.assertNotIn("jane.doe@example.com", page)
        self.assertNotIn("bob@example.org", page)

    def test_quiz_render_redacts(self):
        real = [_post("Contact a%d@example.com please now." % i) for i in range(3)]
        page = quiz.render(real, "AI says c@example.com", 1)
        self.assertNotIn("@example.com", page)
        self.assertIn("[REDACTED:email]", page)

    def test_quiz_default_path(self):
        ids = self._confirm(3)
        did = drafts.save(self.store, "Draft.", "x")
        code, _, _ = run_cli("quiz", "--real", ",".join(ids), "--generated", did)
        self.assertEqual(code, 0)
        self.assertTrue((self.store.share_dir / "quiz.html").exists())

    def test_quiz_rejects_unconfirmed(self):
        ids = self._confirm(2)
        p = _post("Pending only post.")
        posts.add_pending(self.store, [p])
        did = drafts.save(self.store, "Draft.", "x")
        code, _, err = run_cli("quiz", "--real", ",".join(ids + [p.id]), "--generated", did)
        self.assertEqual(code, 1)
        self.assertIn(p.id, err)

    def test_quiz_needs_three_and_known_draft(self):
        ids = self._confirm(3)
        did = drafts.save(self.store, "Draft.", "x")
        self.assertEqual(run_cli("quiz", "--real", ",".join(ids[:2]), "--generated", did)[0], 1)
        self.assertEqual(run_cli("quiz", "--real", ",".join(ids), "--generated", "nope")[0], 1)


if __name__ == "__main__":
    unittest.main()
