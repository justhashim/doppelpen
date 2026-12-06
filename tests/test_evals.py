from __future__ import annotations

import importlib.util
import io
import contextlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from soundslikeme.errors import UserError
from tests.helpers import TempHome

REPO = Path(__file__).resolve().parent.parent
EVALS = REPO / "evals"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, EVALS / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


discriminate = _load("discriminate")
blind_prepare = _load("blind_prepare")
blind_score = _load("blind_score")


def _stats(em_dash: float = 0.0, semicolon: float = 0.0) -> dict:
    """Minimal stats shape that soundslikeme.check reads: the chat block only."""
    return {
        "chat": {
            "messages": 100,
            "words": 5000,
            "per_1k_words": {"em_dash": em_dash, "semicolon": semicolon},
            "sentence_len": {"p10": 4, "p50": 9, "p90": 20},
            "never_used": [],
        },
        "platforms": {},
    }


REAL_POSTS = [
    "We shipped the fix on Tuesday. It took three hours. Two of them were lunch.",
    "The old parser ignored blank lines. Nobody noticed for a year. I noticed on day one.",
    "Plan: read the log, find the bad line, delete it. Done before the coffee cooled.",
]

GENERIC_POSTS = [
    "Innovation is a journey, not a destination — and every leader must embrace it.",
    "Our team is thrilled — truly — to share a game-changer; growth never stops; onward.",
    "Let’s delve into the tapestry of modern work — resilience, synergy, impact.",
]


class TestDiscriminateEvaluate(unittest.TestCase):
    def test_separates_punctuation_habits(self) -> None:
        stats = _stats(em_dash=0.0, semicolon=0.0)  # the user never uses em dashes or semicolons
        result = discriminate.evaluate(REAL_POSTS, GENERIC_POSTS, stats, [], "linkedin")
        self.assertEqual(result["real_correct"], len(REAL_POSTS))
        self.assertEqual(result["generic_correct"], len(GENERIC_POSTS))
        self.assertEqual(result["accuracy"], 1.0)
        self.assertGreater(result["generic_mean"], result["real_mean"])
        self.assertGreater(result["generic_mean"], 0)
        self.assertEqual(result["real_mean"], 0.0)

    def test_long_real_post_beats_short_generic_post_on_rate(self) -> None:
        # Both posts have one flag. Raw counts cannot tell them apart (the generic post
        # would be called real). Per 100 words the long post is clean and the short one is not.
        stats = _stats(em_dash=0.0)
        long_real = " ".join(["We shipped the fix and wrote it down for later."] * 60)
        short_generic = "Innovation \u2014 truly \u2014 is a game-changer \u2014 onward."
        long_real = long_real + " One more sentence \u2014 with a dash \u2014 in it."
        result = discriminate.evaluate([long_real], [short_generic], stats, [], "linkedin")
        self.assertEqual(result["real_correct"], 1)
        self.assertEqual(result["generic_correct"], 1)
        self.assertEqual(result["accuracy"], 1.0)
        self.assertLess(result["real_mean"], result["generic_mean"])

    def test_threshold_is_midpoint_of_means(self) -> None:
        stats = _stats()
        result = discriminate.evaluate(REAL_POSTS, GENERIC_POSTS, stats, [], "linkedin")
        expected = (result["real_mean"] + result["generic_mean"]) / 2
        self.assertAlmostEqual(result["threshold"], expected)

    def test_empty_group_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            discriminate.evaluate([], GENERIC_POSTS, _stats(), [], "linkedin")


class TestDiscriminateInputs(unittest.TestCase):
    def test_load_real_reads_md_and_txt_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("First post.", encoding="utf-8")
            (root / "b.txt").write_text("Second post.", encoding="utf-8")
            (root / "notes.json").write_text("{}", encoding="utf-8")
            texts = discriminate.load_real(root)
        self.assertEqual(texts, ["First post.", "Second post."])

    def test_load_generic_splits_on_dash_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "generic.md"
            path.write_text("One post.\n\nSecond line.\n---\nAnother post.\n---\n", encoding="utf-8")
            posts = discriminate.load_generic(path)
        self.assertEqual(posts, ["One post.\n\nSecond line.", "Another post."])

    def test_shipped_generic_file_has_ten_posts(self) -> None:
        posts = discriminate.load_generic(EVALS / "data" / "generic_ai_posts.md")
        self.assertEqual(len(posts), 10)
        for post in posts:
            self.assertGreater(len(post.split()), 20)


class TestDiscriminateCli(TempHome):
    def test_missing_stats_is_a_user_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"
            real.mkdir()
            (real / "a.md").write_text("A post.", encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                code = discriminate.main(["--real", str(real), "--generic",
                                          str(EVALS / "data" / "generic_ai_posts.md")])
        self.assertEqual(code, 1)

    def test_prints_accuracy_with_stats_on_disk(self) -> None:
        (self.home / "stats.json").write_text(json.dumps(_stats()), encoding="utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(tmp) / "real"
            real.mkdir()
            for i, text in enumerate(REAL_POSTS):
                (real / ("p%d.md" % i)).write_text(text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = discriminate.main(["--real", str(real), "--generic",
                                          str(EVALS / "data" / "generic_ai_posts.md")])
        self.assertEqual(code, 0)
        self.assertIn("accuracy", out.getvalue())


def _real_and_generated(tmp: Path, n_real: int = 4, n_gen: int = 4) -> tuple:
    heldout = tmp / "heldout"
    generated = tmp / "generated"
    heldout.mkdir()
    generated.mkdir()
    for i in range(n_real):
        (heldout / ("r%02d.md" % i)).write_text("Real post number %d." % i, encoding="utf-8")
    for i in range(n_gen):
        (generated / ("g%02d.md" % i)).write_text("Generated draft number %d." % i, encoding="utf-8")
    return heldout, generated


class TestBlindPrepare(unittest.TestCase):
    def test_same_seed_gives_same_pairs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            heldout, generated = _real_and_generated(Path(tmp))
            first = blind_prepare.build(heldout, generated, seed=7)
            second = blind_prepare.build(heldout, generated, seed=7)
            other = blind_prepare.build(heldout, generated, seed=8)
        self.assertEqual(first, second)
        self.assertNotEqual(first, other)

    def test_each_pair_has_one_real_side_named_by_answer(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            heldout, generated = _real_and_generated(Path(tmp))
            pairs = blind_prepare.build(heldout, generated, seed=1)
        self.assertEqual(len(pairs), 4)
        for pair in pairs:
            self.assertIn(pair["answer"], ("a", "b"))
            real_side = pair[pair["answer"]]
            other_side = pair["b" if pair["answer"] == "a" else "a"]
            self.assertTrue(real_side.startswith("Real post"))
            self.assertTrue(other_side.startswith("Generated draft"))

    def test_sheet_has_no_answers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            heldout, generated = _real_and_generated(Path(tmp))
            pairs = blind_prepare.build(heldout, generated, seed=1)
            sheet = blind_prepare.sheet(pairs)
        self.assertEqual(len(sheet), len(pairs))
        for row in sheet:
            self.assertEqual(set(row), {"pair", "a", "b"})

    def test_cli_writes_pairs_and_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            heldout, generated = _real_and_generated(root, 2, 2)
            out = root / "pairs.json"
            with contextlib.redirect_stdout(io.StringIO()):
                code = blind_prepare.main(["--heldout", str(heldout), "--generated", str(generated),
                                           "--out", str(out), "--seed", "3"])
            self.assertEqual(code, 0)
            pairs = json.loads(out.read_text(encoding="utf-8"))
            sheet = json.loads(out.with_name("pairs.sheet.json").read_text(encoding="utf-8"))
        self.assertEqual(len(pairs), 2)
        self.assertEqual(len(sheet), 2)
        self.assertNotIn("answer", json.dumps(sheet))


class TestBlindScore(unittest.TestCase):
    def _pairs(self) -> list:
        return [
            {"pair": 1, "a": "x", "b": "y", "answer": "a"},
            {"pair": 2, "a": "x", "b": "y", "answer": "b"},
            {"pair": 3, "a": "x", "b": "y", "answer": "a"},
        ]

    def test_counts_pairs_where_judge_picked_generated(self) -> None:
        verdicts = [{"pair": 1, "pick": "a"}, {"pair": 2, "pick": "a"}, {"pair": 3, "pick": "b"}]
        fooled, total = blind_score.score(self._pairs(), verdicts)
        self.assertEqual((fooled, total), (2, 3))

    def test_missing_verdict_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            blind_score.score(self._pairs(), [{"pair": 1, "pick": "a"}])

    def test_bad_pick_is_a_user_error(self) -> None:
        verdicts = [{"pair": 1, "pick": "c"}, {"pair": 2, "pick": "a"}, {"pair": 3, "pick": "a"}]
        with self.assertRaises(UserError):
            blind_score.score(self._pairs(), verdicts)

    def test_cli_prints_fooled_line(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pairs_path = root / "pairs.json"
            verdicts_path = root / "verdicts.json"
            pairs_path.write_text(json.dumps(self._pairs()), encoding="utf-8")
            verdicts_path.write_text(json.dumps([{"pair": 1, "pick": "a"}, {"pair": 2, "pick": "b"},
                                                 {"pair": 3, "pick": "b"}]), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = blind_score.main(["--pairs", str(pairs_path), "--verdicts", str(verdicts_path)])
        self.assertEqual(code, 0)
        self.assertIn("fooled: 1/3", out.getvalue())


class TestMalformedInput(unittest.TestCase):
    def _pairs(self) -> list:
        return [{"pair": 1, "a": "x", "b": "y", "answer": "a"}]

    def _cli_error(self, pairs_text: str, verdicts_text: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pairs.json").write_text(pairs_text, encoding="utf-8")
            (root / "verdicts.json").write_text(verdicts_text, encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                code = blind_score.main(["--pairs", str(root / "pairs.json"),
                                         "--verdicts", str(root / "verdicts.json")])
        self.assertEqual(code, 1)
        message = err.getvalue()
        self.assertNotIn("Traceback", message)
        self.assertEqual(len(message.strip().splitlines()), 1)
        return message

    def test_verdicts_list_of_strings_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            blind_score.score(self._pairs(), ["x"])
        self._cli_error(json.dumps(self._pairs()), json.dumps(["x"]))

    def test_verdicts_dict_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            blind_score.score(self._pairs(), {"a": 1})
        self._cli_error(json.dumps(self._pairs()), json.dumps({"a": 1}))

    def test_pairs_dict_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            blind_score.score({"x": 1}, [{"pair": 1, "pick": "a"}])
        self._cli_error(json.dumps({"x": 1}), json.dumps([{"pair": 1, "pick": "a"}]))

    def test_pair_missing_answer_is_a_user_error(self) -> None:
        pairs = [{"pair": 1, "a": "x", "b": "y"}]
        with self.assertRaises(UserError):
            blind_score.score(pairs, [{"pair": 1, "pick": "a"}])
        self._cli_error(json.dumps(pairs), json.dumps([{"pair": 1, "pick": "a"}]))


class TestNonUtf8Input(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bad = self.root / "bad.md"
        self.bad.write_bytes(b"caf\xe9 without UTF-8\xff")

    def test_discriminate_load_real_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            discriminate.load_real(self.root)

    def test_discriminate_load_generic_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            discriminate.load_generic(self.bad)

    def test_discriminate_cli_exits_1_without_traceback(self) -> None:
        real = self.root / "real"
        real.mkdir()
        (real / "bad.md").write_bytes(b"\xff\xfe bad")
        store = self.root / "store"
        store.mkdir()
        (store / "stats.json").write_text(json.dumps(_stats()), encoding="utf-8")
        err = io.StringIO()
        with mock.patch.dict(os.environ, {"SOUNDSLIKEME_HOME": str(store)}), \
                contextlib.redirect_stderr(err):
            code = discriminate.main(["--real", str(real), "--generic",
                                      str(EVALS / "data" / "generic_ai_posts.md")])
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err.getvalue())

    def test_blind_prepare_load_real_is_a_user_error(self) -> None:
        with self.assertRaises(UserError):
            blind_prepare.load_real(self.root)

    def test_blind_prepare_cli_exits_1_without_traceback(self) -> None:
        generated = self.root / "generated"
        generated.mkdir()
        (generated / "g.md").write_text("A draft.", encoding="utf-8")
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = blind_prepare.main(["--heldout", str(self.root), "--generated", str(generated),
                                       "--out", str(self.root / "pairs.json")])
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main()
