from __future__ import annotations

import unittest

from soundslikeme.text import normalize, split_sentences, words


class TestSplitSentences(unittest.TestCase):
    def test_split_sentences_on_punctuation_and_line_breaks(self):
        t = "I broke prod. Again!\nIt was a Friday?  Obviously..."
        self.assertEqual(
            split_sentences(t),
            ["I broke prod.", "Again!", "It was a Friday?", "Obviously..."],
        )

    def test_split_keeps_decimals_and_urls(self):
        self.assertEqual(
            split_sentences("v2.5 shipped at example.com today."),
            ["v2.5 shipped at example.com today."],
        )

    def test_drops_empty_pieces(self):
        self.assertEqual(split_sentences("\n\n  Hi there.  \n\n"), ["Hi there."])


class TestWords(unittest.TestCase):
    def test_words_keeps_contractions(self):
        self.assertEqual(words("Don't stop, 3 times!"), ["Don't", "stop", "3", "times"])

    def test_words_treats_curly_apostrophe_as_straight(self):
        self.assertEqual(words("Don\u2019t stop"), ["Don\u2019t", "stop"])


class TestNormalize(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize("  Hello,   WORLD!! "), "hello world")
