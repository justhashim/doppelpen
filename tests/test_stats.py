from __future__ import annotations

import json
import unittest

from soundslikeme import posts, stats
from soundslikeme.importers import make_post
from soundslikeme.store import Store, read_json, read_jsonl, write_json, write_jsonl
from tests.helpers import TempHome, run_cli


def _mark_initialised(store: Store) -> None:
    store.extraction_report.parent.mkdir(parents=True, exist_ok=True)
    write_json(store.extraction_report, {})


def _confirmed_post(store: Store, platform: str, text: str) -> str:
    """Add one post, confirm it, and return its id."""
    post = make_post(platform, text, origin="file", date="2026-01-01")
    posts.add_pending(store, [post])
    posts.set_status(store, [post.id], posts.CONFIRMED)
    return post.id


class BlockEmptyTests(unittest.TestCase):
    def test_empty_input_gives_zeros_not_errors(self):
        block = stats.block([])
        self.assertEqual(block["messages"], 0)
        self.assertEqual(block["words"], 0)
        self.assertEqual(block["sentence_len"], {"p10": 0, "p50": 0, "p90": 0})
        self.assertEqual(block["para_len"], {"p50": 0, "p90": 0})
        self.assertEqual(block["per_1k_words"]["em_dash"], 0.0)
        self.assertEqual(block["lowercase_start_ratio"], 0)
        self.assertEqual(block["top_words"], [])
        self.assertEqual(block["openers"], [])
        self.assertEqual(set(block["slang"]), {
            "idk", "tbh", "ngl", "lol", "lmao", "imo", "btw", "gonna", "kinda", "ok", "bro"})
        self.assertTrue(all(count == 0 for count in block["slang"].values()))
        self.assertEqual(block["never_used"], stats.load_phrases())

    def test_exact_key_set(self):
        block = stats.block(["Hello there friend."])
        self.assertEqual(set(block), {
            "messages", "words", "sentence_len", "para_len", "per_1k_words",
            "lowercase_start_ratio", "top_words", "openers", "slang", "never_used"})
        self.assertEqual(set(block["per_1k_words"]), {
            "em_dash", "semicolon", "exclamation", "question", "ellipsis", "emoji"})


class BlockNumbersTests(unittest.TestCase):
    def test_sentence_length_nearest_rank_percentiles(self):
        # Sentences of 4, 6 and 8 words: p50 is the middle one.
        text = "one two three four. " + "a b c d e f. " + "g h i j k l m n."
        block = stats.block([text])
        self.assertEqual(block["sentence_len"]["p50"], 6)
        self.assertEqual(block["sentence_len"]["p10"], 4)
        self.assertEqual(block["sentence_len"]["p90"], 8)

    def test_paragraph_length_counts_sentences_per_paragraph(self):
        text = "First one. Second one.\n\nThird one.\n\nFourth one. Fifth one. Sixth one."
        block = stats.block([text])
        # Paragraphs have 2, 1 and 3 sentences: p50 is 2, p90 is 3.
        self.assertEqual(block["para_len"], {"p50": 2, "p90": 3})

    def test_em_dash_rate_per_thousand_words(self):
        text = "alpha—" + " ".join(["alpha"] * 499)  # 500 words, one em dash
        block = stats.block([text])
        self.assertEqual(block["words"], 500)
        self.assertEqual(block["per_1k_words"]["em_dash"], 2.0)

    def test_punctuation_rates(self):
        text = "Wait; really? Yes! Hmm... ok… fine"
        block = stats.block([text])
        per = block["per_1k_words"]
        words = block["words"]
        self.assertEqual(words, 6)
        self.assertEqual(per["semicolon"], round(1000 / 6, 2))
        self.assertEqual(per["question"], round(1000 / 6, 2))
        self.assertEqual(per["exclamation"], round(1000 / 6, 2))
        # "..." and the single ellipsis character each count once.
        self.assertEqual(per["ellipsis"], round(2000 / 6, 2))

    def test_emoji_counted(self):
        block = stats.block(["Great work \U0001F680\U0001F680 today"])
        self.assertEqual(block["per_1k_words"]["emoji"], round(2000 / 3, 2))

    def test_lowercase_start_ratio(self):
        block = stats.block(["this starts lower. And this is upper. so is this one."])
        self.assertEqual(block["lowercase_start_ratio"], round(2 / 3, 3))

    def test_top_words_exclude_stopwords_and_short_words(self):
        block = stats.block(["The quartz quartz engine is a big engine. Big quartz."])
        top = dict((word, count) for word, count in block["top_words"])
        self.assertEqual(top["quartz"], 3)
        self.assertEqual(top["engine"], 2)
        self.assertNotIn("the", top)
        self.assertNotIn("is", top)
        self.assertNotIn("a", top)

    def test_openers_count_first_word_per_message(self):
        block = stats.block(["Honestly it broke.", "Honestly no idea.", "Anyway, moving on now."])
        self.assertEqual(block["openers"][0], ["honestly", 2])
        self.assertIn(["anyway", 1], block["openers"])

    def test_slang_counts(self):
        block = stats.block(["idk tbh, ngl that is kinda bro. IDK again lol"])
        self.assertEqual(block["slang"]["idk"], 2)
        self.assertEqual(block["slang"]["tbh"], 1)
        self.assertEqual(block["slang"]["kinda"], 1)
        self.assertEqual(block["slang"]["bro"], 1)
        self.assertEqual(block["slang"]["lmao"], 0)

    def test_never_used_lists_absent_phrases(self):
        block = stats.block(["We will delve into it."])
        self.assertNotIn("delve", block["never_used"])
        self.assertIn("tapestry", block["never_used"])

    def test_never_used_drops_phrase_when_present(self):
        block = stats.block(["It's not just a tool, it is a testament to care."])
        self.assertNotIn("testament", block["never_used"])
        self.assertNotIn("it's not just", block["never_used"])

    def test_never_used_matches_curly_apostrophes(self):
        block = stats.block(["It’s not just a tool."])
        self.assertNotIn("it's not just", block["never_used"])

    def test_urls_do_not_leak_into_word_stats(self):
        texts = [
            "See https://github.com/example/repo for details, honestly worth a look.",
            "Also www.example.com/post has the write-up, going to read it again.",
            "Honestly the link https://example.org/page is fine, no notes.",
        ]
        block = stats.block(texts)
        top = [word for word, _ in block["top_words"]]
        openers = [word for word, _ in block["openers"]]
        for fragment in ("https", "www", "com", "github", "org"):
            self.assertNotIn(fragment, top)
            self.assertNotIn(fragment, openers)
        self.assertIn(["honestly", 1], block["openers"])
        self.assertIn(["see", 1], block["openers"])

    def test_messages_and_words(self):
        block = stats.block(["one two three four", "five six"])
        self.assertEqual(block["messages"], 2)
        self.assertEqual(block["words"], 6)


class PhraseListTests(unittest.TestCase):
    def test_required_phrases_present(self):
        phrases = stats.load_phrases()
        for phrase in ("delve", "tapestry", "testament", "landscape", "game-changer", "unlock",
                       "elevate", "seamless", "leverage", "in today's fast-paced", "it's not just",
                       "let that sink in", "here's the thing", "i'm thrilled to announce", "humbled"):
            self.assertIn(phrase, phrases)

    def test_header_credits_sources(self):
        text = stats.PHRASES_PATH.read_text(encoding="utf-8")
        self.assertIn("Signs of AI writing", text)
        self.assertIn("blader/humanizer", text)


class RecordHumorTests(TempHome):
    def setUp(self):
        super().setUp()
        self.store = Store()
        _mark_initialised(self.store)

    def test_mean_and_max_over_posts(self):
        a = _confirmed_post(self.store, "linkedin", "A funny post about bugs.")
        b = _confirmed_post(self.store, "linkedin", "Another post with jokes in it.")
        stats.record_humor(self.store, a, 1, ["opener"])
        stats.record_humor(self.store, b, 3, ["middle", "last"])
        summary = stats.humor_summary(self.store, None)
        self.assertEqual(summary["posts_annotated"], 2)
        self.assertEqual(summary["jokes_per_post_mean"], 2.0)
        self.assertEqual(summary["jokes_per_post_max"], 3)
        self.assertEqual(summary["positions"], {"opener": 1, "middle": 1, "last": 1})

    def test_rerecording_replaces_the_post(self):
        a = _confirmed_post(self.store, "x", "Short joke post here.")
        stats.record_humor(self.store, a, 1, ["opener"])
        stats.record_humor(self.store, a, 4, ["last"])
        rows = read_jsonl(self.store.humor)
        self.assertEqual(len(rows), 1)
        summary = stats.humor_summary(self.store, None)
        self.assertEqual(summary["jokes_per_post_max"], 4)
        self.assertEqual(summary["positions"], {"opener": 0, "middle": 0, "last": 1})

    def test_platform_filter(self):
        a = _confirmed_post(self.store, "x", "Tweet style joke here.")
        b = _confirmed_post(self.store, "medium", "Long form joke written here.")
        stats.record_humor(self.store, a, 5, ["opener"])
        stats.record_humor(self.store, b, 1, ["last"])
        self.assertEqual(stats.humor_summary(self.store, "medium")["jokes_per_post_max"], 1)
        self.assertEqual(stats.humor_summary(self.store, "x")["posts_annotated"], 1)

    def test_empty_summary(self):
        summary = stats.humor_summary(self.store, None)
        self.assertEqual(summary["posts_annotated"], 0)
        self.assertEqual(summary["jokes_per_post_mean"], 0.0)
        self.assertEqual(summary["jokes_per_post_max"], 0)
        self.assertEqual(summary["jokes_per_100_words"], 0.0)

    def test_jokes_per_100_words_scales_with_post_length(self):
        short = _confirmed_post(self.store, "x", "one two three four five.")
        long = _confirmed_post(
            self.store, "x",
            "six seven eight nine ten eleven twelve thirteen fourteen fifteen.")
        stats.record_humor(self.store, short, 1, ["opener"])
        stats.record_humor(self.store, long, 2, ["middle"])
        summary = stats.humor_summary(self.store, None)
        # 3 jokes over 15 words: 100 * 3 / 15 = 20.0.
        self.assertEqual(summary["jokes_per_100_words"], 20.0)
        self.assertEqual(summary["jokes_per_post_mean"], 1.5)

    def test_invalid_position_rejected(self):
        a = _confirmed_post(self.store, "x", "Some joke text here.")
        with self.assertRaises(stats.UserError):
            stats.record_humor(self.store, a, 1, ["ending"])


class BuildTests(TempHome):
    def test_build_writes_stats_json(self):
        store = Store()
        _mark_initialised(store)
        store.prompts.parent.mkdir(parents=True, exist_ok=True)
        write_jsonl(store.prompts, [{"source": "claude_code", "text": "Hello there, friend.",
                                     "timestamp": "2026-01-01"}])
        _confirmed_post(store, "linkedin", "A linkedin post with some words.")
        _confirmed_post(store, "x", "A tweet with a few words.")
        result = stats.build(store)
        on_disk = read_json(store.stats)
        self.assertEqual(on_disk, json.loads(json.dumps(result)))
        self.assertEqual(result["version"], 1)
        self.assertEqual(result["chat"]["messages"], 1)
        self.assertEqual(set(result["platforms"]), {"linkedin", "x"})
        self.assertEqual(result["platforms"]["x"]["messages"], 1)
        self.assertEqual(set(result["humor"]), {"all", "linkedin", "x"})


class CliTests(TempHome):
    def test_stats_before_setup_exits_2(self):
        code, _, err = run_cli("stats")
        self.assertEqual(code, 2)
        self.assertIn("soundslikeme setup", err)

    def test_stats_prints_summary(self):
        store = Store()
        _mark_initialised(store)
        code, out, _ = run_cli("stats")
        self.assertEqual(code, 0)
        self.assertIn("Chat samples", out)
        self.assertTrue(store.stats.exists())

    def test_humor_summary_flags_too_few_posts(self):
        store = Store()
        _mark_initialised(store)
        pid = _confirmed_post(store, "x", "A short joke post here.")
        stats.record_humor(store, pid, 1, ["opener"])
        code, out, _ = run_cli("stats")
        self.assertEqual(code, 0)
        self.assertIn("(too few posts to call it a habit)", out)

    def test_humor_summary_has_no_caveat_from_three_posts(self):
        store = Store()
        _mark_initialised(store)
        for i in range(3):
            pid = _confirmed_post(store, "x", "Joke post number %d here." % i)
            stats.record_humor(store, pid, 1, ["opener"])
        code, out, _ = run_cli("stats")
        self.assertEqual(code, 0)
        self.assertNotIn("too few posts to call it a habit", out)

    def test_humor_records_confirmed_post(self):
        store = Store()
        _mark_initialised(store)
        pid = _confirmed_post(store, "linkedin", "A post with one joke in it.")
        code, _, _ = run_cli("humor", pid, "--jokes", "2", "--where", "opener,last")
        self.assertEqual(code, 0)
        rows = read_jsonl(store.humor)
        self.assertEqual(rows[0]["post_id"], pid)
        self.assertEqual(rows[0]["jokes"], 2)
        self.assertEqual(sorted(rows[0]["where"]), ["last", "opener"])

    def test_humor_rejects_unconfirmed_post(self):
        store = Store()
        _mark_initialised(store)
        post = make_post("x", "Pending tweet text here.", origin="file")
        posts.add_pending(store, [post])
        code, _, err = run_cli("humor", post.id, "--jokes", "1", "--where", "middle")
        self.assertEqual(code, 1)
        self.assertIn("confirmed", err)
        self.assertFalse(store.humor.exists())

    def test_humor_rejects_unknown_post(self):
        store = Store()
        _mark_initialised(store)
        code, _, err = run_cli("humor", "000000000000", "--jokes", "1", "--where", "middle")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)

    def test_humor_rejects_bad_where(self):
        store = Store()
        _mark_initialised(store)
        pid = _confirmed_post(store, "x", "Some joke text here.")
        code, _, _ = run_cli("humor", pid, "--jokes", "1", "--where", "ending")
        self.assertEqual(code, 1)

    def test_humor_before_setup_exits_2(self):
        code, _, _ = run_cli("humor", "abc", "--jokes", "1", "--where", "middle")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
