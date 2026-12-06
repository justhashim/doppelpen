from __future__ import annotations

import unittest

from soundslikeme.errors import UserError
from soundslikeme.importers import make_post, post_id
from soundslikeme.store import Store, write_json
from soundslikeme import posts
from tests.helpers import TempHome, run_cli


def _mark_initialised(store: Store) -> None:
    store.extraction_report.parent.mkdir(parents=True, exist_ok=True)
    write_json(store.extraction_report, {})


class PostIdTests(unittest.TestCase):
    def test_id_ignores_case_and_punctuation(self):
        self.assertEqual(post_id("medium", "Hello, World!"), post_id("medium", "hello world"))

    def test_id_depends_on_platform(self):
        self.assertNotEqual(post_id("medium", "same"), post_id("linkedin", "same"))

    def test_id_is_twelve_hex_chars(self):
        pid = post_id("x", "anything")
        self.assertEqual(len(pid), 12)
        int(pid, 16)


class PendingFlowTests(TempHome):
    def setUp(self):
        super().setUp()
        self.store = Store()
        self.p1 = make_post("medium", "First post text.", origin="file", date="2024-01-02")
        self.p2 = make_post("medium", "Second post text.", origin="file", date="2024-02-03")
        self.p3 = make_post("medium", "Third post text.", origin="file", date="2024-03-04")

    def test_pending_confirm_reject_flow(self):
        self.assertEqual(posts.add_pending(self.store, [self.p1, self.p2, self.p3]), 3)
        posts.set_status(self.store, [self.p1.id], "confirmed")
        posts.set_status(self.store, [self.p2.id], "rejected")
        self.assertEqual([p.id for p in posts.confirmed(self.store)], [self.p1.id])
        self.assertEqual(posts.add_pending(self.store, [self.p1, self.p2, self.p3]), 0)
        self.assertEqual([r["id"] for r in posts.page(self.store, 1)], [self.p3.id])

    def test_page_size_and_bounds(self):
        batch = [make_post("x", "post number %d" % i, origin="file") for i in range(5)]
        posts.add_pending(self.store, batch)
        self.assertEqual(len(posts.page(self.store, 1, size=2)), 2)
        self.assertEqual(len(posts.page(self.store, 3, size=2)), 1)
        self.assertEqual(posts.page(self.store, 4, size=2), [])
        with self.assertRaises(UserError):
            posts.page(self.store, 0)

    def test_unknown_id_changes_nothing(self):
        posts.add_pending(self.store, [self.p1])
        with self.assertRaises(UserError):
            posts.set_status(self.store, [self.p1.id, "nosuchid0000"], "confirmed")
        self.assertEqual(posts.confirmed(self.store), [])

    def test_confirm_and_reject_from_cli(self):
        posts.add_pending(self.store, [self.p1, self.p2])
        code, out, err = run_cli("posts", "confirm", self.p1.id)
        self.assertEqual(code, 0, err)
        code, _, _ = run_cli("posts", "reject", "--page", "1")
        self.assertEqual(code, 0)
        self.assertEqual([p.id for p in posts.confirmed(self.store)], [self.p1.id])
        self.assertEqual(posts.page(self.store, 1), [])

    def test_pending_listing_lines(self):
        posts.add_pending(self.store, [self.p1])
        code, out, _ = run_cli("posts", "pending")
        self.assertEqual(code, 0)
        self.assertIn("%s  2024-01-02  medium  First post text." % self.p1.id, out)
        self.assertIn("reject", out)

    def test_posts_work_before_setup(self):
        code, _, err = run_cli("posts", "pending")
        self.assertEqual(code, 0, err)

    def test_list_shows_all_statuses_by_default(self):
        posts.add_pending(self.store, [self.p1, self.p2, self.p3])
        posts.set_status(self.store, [self.p1.id], "confirmed")
        posts.set_status(self.store, [self.p2.id], "rejected")
        code, out, err = run_cli("posts", "list")
        self.assertEqual(code, 0, err)
        for post, status in ((self.p1, "confirmed"), (self.p2, "rejected"),
                             (self.p3, "pending")):
            self.assertIn("%s  medium  %s  %s" % (post.id, status, post.text), out)

    def test_list_filters_by_status(self):
        posts.add_pending(self.store, [self.p1, self.p2, self.p3])
        posts.set_status(self.store, [self.p1.id], "confirmed")
        posts.set_status(self.store, [self.p2.id], "rejected")
        code, out, err = run_cli("posts", "list", "--status", "confirmed")
        self.assertEqual(code, 0, err)
        self.assertIn(self.p1.id, out)
        self.assertNotIn(self.p2.id, out)
        self.assertNotIn(self.p3.id, out)

    def test_list_filters_by_platform(self):
        tweet = make_post("x", "A tweet of mine.", origin="file")
        posts.add_pending(self.store, [self.p1, tweet])
        posts.set_status(self.store, [self.p1.id, tweet.id], "confirmed")
        code, out, err = run_cli("posts", "list", "--platform", "x")
        self.assertEqual(code, 0, err)
        self.assertIn(tweet.id, out)
        self.assertNotIn(self.p1.id, out)

    def test_list_redacts_text_and_collapses_newlines(self):
        post = make_post("medium", "Mail a@example.com\nfor details\n" + "word " * 30,
                         origin="file")
        posts.add_pending(self.store, [post])
        code, out, err = run_cli("posts", "list")
        self.assertEqual(code, 0, err)
        self.assertIn("[REDACTED:email]", out)
        self.assertNotIn("a@example.com", out)
        line = [row for row in out.splitlines() if post.id in row][0]
        snippet = line.split("  ")[3]
        self.assertNotIn("\n", snippet)
        self.assertLessEqual(len(snippet), 60)

    def test_list_with_no_posts(self):
        code, out, err = run_cli("posts", "list")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), "No posts.")


class SamplesTests(TempHome):
    def test_only_confirmed_posts_appear_in_samples(self):
        store = Store()
        _mark_initialised(store)
        confirmed = make_post("medium", "A confirmed post of mine.", origin="file")
        pending = make_post("medium", "A pending post nobody checked.", origin="file")
        rejected = make_post("linkedin", "An AI-written post.", origin="paste")
        posts.add_pending(store, [confirmed, pending, rejected])
        posts.set_status(store, [confirmed.id], "confirmed")
        posts.set_status(store, [rejected.id], "rejected")

        code, out, err = run_cli("samples")
        self.assertEqual(code, 0, err)
        self.assertIn("## Posts (medium)", out)
        self.assertIn("> A confirmed post of mine.", out)
        self.assertNotIn("pending post nobody", out)
        self.assertNotIn("AI-written", out)
        self.assertNotIn("## Posts (linkedin)", out)

    def test_post_samples_are_redacted_at_output(self):
        store = Store()
        _mark_initialised(store)
        secret = "sk-ant-api03-AbC123xyz789def456ghi"
        email = "someone.private@example.com"
        post = make_post("medium", "Mail me at %s, key %s please." % (email, secret), origin="file")
        posts.add_pending(store, [post])
        posts.set_status(store, [post.id], "confirmed")
        code, out, err = run_cli("samples")
        self.assertEqual(code, 0, err)
        self.assertIn("## Posts (medium)", out)
        self.assertIn("[REDACTED:", out)
        self.assertNotIn(secret, out)
        self.assertNotIn(email, out)
        self.assertEqual(posts.confirmed(store)[0].text, post.text)  # stored text untouched

    def test_platform_filter_limits_post_samples(self):
        store = Store()
        _mark_initialised(store)
        medium_post = make_post("medium", "Medium words.", origin="file")
        blog_post = make_post("blog", "Blog words.", origin="file")
        posts.add_pending(store, [medium_post, blog_post])
        posts.set_status(store, [medium_post.id, blog_post.id], "confirmed")
        code, out, _ = run_cli("samples", "--platform", "blog")
        self.assertEqual(code, 0)
        self.assertIn("## Posts (blog)", out)
        self.assertNotIn("## Posts (medium)", out)


if __name__ == "__main__":
    unittest.main()
