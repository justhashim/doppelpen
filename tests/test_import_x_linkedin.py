from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from soundslikeme.importers import ImportFailed, linkedin, x
from soundslikeme.posts import PENDING
from soundslikeme.store import Store, read_jsonl
from tests.helpers import TempHome, run_cli

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TWEETS_JS = FIXTURES / "x" / "tweets.js"
SHARES_CSV = FIXTURES / "linkedin" / "Shares.csv"


class XArchiveTests(unittest.TestCase):
    def test_archive_skips_retweets_and_short_tweets(self):
        found = x.load_archive(TWEETS_JS)
        self.assertEqual(len(found), 2)
        self.assertEqual({p.origin for p in found}, {"x_archive"})
        self.assertEqual({p.platform for p in found}, {"x"})
        joined = " ".join(p.text for p in found)
        self.assertNotIn("somebody else", joined)
        self.assertNotIn("Too short", joined)

    def test_archive_strips_mentions_and_unescapes_entities(self):
        found = x.load_archive(TWEETS_JS)
        self.assertEqual(found[0].text,
                         "Shipping the small things first makes the big things easier & less scary.")
        self.assertEqual(found[1].text, "Coffee first, then the second draft of the parser.")
        self.assertNotIn("@sample_friend", found[1].text)

    def test_archive_reads_date_and_id(self):
        found = x.load_archive(TWEETS_JS)
        self.assertEqual(found[0].date, "2018-10-10")
        self.assertEqual(found[0].url, "https://x.com/i/web/status/1000000000000000001")

    def test_zip_archive_is_read_through_tweets_js(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "twitter-archive.zip"
            with zipfile.ZipFile(zip_path, "w") as archive:
                archive.writestr("data/tweets.js", TWEETS_JS.read_text(encoding="utf-8"))
            found = x.load_archive(zip_path)
        self.assertEqual(len(found), 2)

    def test_older_tweet_js_prefix_is_stripped(self):
        path = FIXTURES / "x" / "tweet.js"
        found = x.load_archive(path)
        self.assertEqual(len(found), 2)
        self.assertEqual(found[1].text, "Coffee first, then the second draft of the parser.")

    def test_older_tweet_js_inside_zip(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "twitter-archive.zip"
            with zipfile.ZipFile(zip_path, "w") as archive:
                archive.writestr("data/tweet.js", (FIXTURES / "x" / "tweet.js").read_text(encoding="utf-8"))
            found = x.load_archive(zip_path)
        self.assertEqual(len(found), 2)

    def test_archive_without_usable_tweets_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tweets.js"
            path.write_text('window.YTD.tweets.part0 = [{"tweet": {"full_text": "RT @a: no"}}]',
                            encoding="utf-8")
            with self.assertRaises(ImportFailed):
                x.load_archive(path)


OEMBED_BODY = {
    "url": "https://twitter.com/someone/status/1000000000000000009",
    "html": ('<blockquote class="twitter-tweet"><p lang="en" dir="ltr">Writing the parser twice '
             'taught me more than reading it once. <a href="https://t.co/abc">https://t.co/abc</a></p>'
             '&mdash; Some Name (@someone) <a href="https://twitter.com/someone/status/1">'
             'October 10, 2018</a></blockquote>'),
}


class XUrlTests(unittest.TestCase):
    def test_oembed_paragraph_becomes_post_text(self):
        url = "https://x.com/someone/status/1000000000000000009"
        with mock.patch("soundslikeme.importers.net.fetch",
                        return_value=json.dumps(OEMBED_BODY)) as fetch:
            found = x.load_url(url)
        requested = fetch.call_args[0][0]
        self.assertTrue(requested.startswith("https://publish.twitter.com/oembed?"))
        self.assertIn("omit_script=1", requested)
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].origin, "x_url")
        self.assertEqual(found[0].text,
                         "Writing the parser twice taught me more than reading it once. https://t.co/abc")
        self.assertNotIn("Some Name", found[0].text)

    def test_twitter_host_is_accepted(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=json.dumps(OEMBED_BODY)):
            found = x.load_url("https://twitter.com/someone/status/1000000000000000009")
        self.assertEqual(len(found), 1)

    def test_non_status_url_is_rejected(self):
        with mock.patch("soundslikeme.importers.net.fetch") as fetch:
            with self.assertRaises(ImportFailed):
                x.load_url("https://x.com/someone")
        fetch.assert_not_called()

    def test_failed_oembed_points_at_archive(self):
        with mock.patch("soundslikeme.importers.net.fetch",
                        side_effect=ImportFailed("publish.twitter.com returned HTTP 404.")):
            with self.assertRaises(ImportFailed) as ctx:
                x.load_url("https://x.com/someone/status/1000000000000000009")
        self.assertIn("X archive", str(ctx.exception))


class LinkedInExportTests(unittest.TestCase):
    def test_multiline_commentary_kept_intact_and_empty_skipped(self):
        found = linkedin.load_export(SHARES_CSV)
        self.assertEqual(len(found), 2)
        self.assertEqual({p.origin for p in found}, {"linkedin_export"})
        self.assertEqual(found[0].text,
                         "Three lessons from the first year of my side project.\n\n"
                         "First, write the boring parts down.\n"
                         "Second, ship before you feel ready.")
        self.assertEqual(found[0].date, "2024-03-01")
        self.assertEqual(found[0].url,
                         "https://www.linkedin.com/feed/update/urn:li:share:7000000000000000001")
        self.assertNotIn("", [p.text for p in found])

    def test_header_matched_case_insensitively(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Shares.csv"
            path.write_text('date,sharelink,sharecommentary,visibility\n'
                            '2024-01-02 09:00:00,https://example.invalid/a,"A post with four words.",PUBLIC\n',
                            encoding="utf-8")
            found = linkedin.load_export(path)
        self.assertEqual([p.text for p in found], ["A post with four words."])

    def test_export_zip_is_read_through_shares_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "linkedin-export.zip"
            with zipfile.ZipFile(zip_path, "w") as archive:
                archive.writestr("Shares.csv", SHARES_CSV.read_text(encoding="utf-8"))
            found = linkedin.load_export(zip_path)
        self.assertEqual(len(found), 2)

    def test_missing_column_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "Shares.csv"
            path.write_text("Date,ShareLink\n2024-01-02,https://example.invalid\n", encoding="utf-8")
            with self.assertRaises(ImportFailed):
                linkedin.load_export(path)


class XLinkedInCliTests(TempHome):
    def test_x_archive_import_adds_pending_posts(self):
        code, out, err = run_cli("import", str(TWEETS_JS))
        self.assertEqual(code, 0, err)
        self.assertIn("Added 2 posts.", out)
        rows = read_jsonl(Store().posts)
        self.assertEqual([r["status"] for r in rows], [PENDING, PENDING])

    def test_linkedin_import_adds_pending_posts(self):
        code, out, err = run_cli("import", str(SHARES_CSV))
        self.assertEqual(code, 0, err)
        self.assertIn("Added 2 posts.", out)
        rows = read_jsonl(Store().posts)
        self.assertEqual([r["status"] for r in rows], [PENDING, PENDING])

    def test_x_url_import_adds_pending_post(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=json.dumps(OEMBED_BODY)):
            code, out, err = run_cli("import", "https://x.com/someone/status/1000000000000000009")
        self.assertEqual(code, 0, err)
        rows = read_jsonl(Store().posts)
        self.assertEqual([r["status"] for r in rows], [PENDING])

    def test_failed_x_url_writes_nothing(self):
        with mock.patch("soundslikeme.importers.net.fetch",
                        side_effect=ImportFailed("publish.twitter.com returned HTTP 404.")):
            code, _, err = run_cli("import", "https://x.com/someone/status/1000000000000000009")
        self.assertEqual(code, 1)
        self.assertIn("X archive", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(read_jsonl(Store().posts), [])



class FinalWaveImportTests(unittest.TestCase):
    def _corrupt(self, path: Path, member: str, body: str) -> None:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(member, body)
        raw = bytearray(path.read_bytes())
        start = raw.index(member.encode("ascii")) + len(member)
        for i in range(start + 4, start + 40):
            raw[i] ^= 0xFF
        path.write_bytes(bytes(raw))

    def test_x_corrupt_zip_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.zip"
            self._corrupt(path, "data/tweets.js", "window.YTD.tweets.part0 = [] " + "x" * 3000)
            with self.assertRaises(ImportFailed):
                x.load_archive(path)

    def test_linkedin_corrupt_zip_member(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.zip"
            self._corrupt(path, "Shares.csv", "Date,ShareLink,ShareCommentary\n" + "a,b,c\n" * 800)
            with self.assertRaises(ImportFailed):
                linkedin.load_export(path)

    def test_x_non_dict_tweet_row_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tweets.js"
            good = {"tweet": {"id_str": "1", "full_text": "a decent tweet with enough words in it today",
                              "created_at": "Mon Jan 01 10:00:00 +0000 2024"}}
            path.write_text("window.YTD.tweets.part0 = " + json.dumps([{"tweet": "str"}, {"tweet": 5},
                                                                       {"tweet": None}, good]),
                            encoding="utf-8")
            found = x.load_archive(path)
            self.assertEqual(len(found), 1)


if __name__ == "__main__":
    unittest.main()
