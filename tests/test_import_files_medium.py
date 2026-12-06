from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock
from urllib.error import URLError

from soundslikeme.importers import ImportFailed, files, medium
from soundslikeme.store import Store, read_jsonl
from tests.helpers import TempHome, run_cli

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "medium"

FIRST_POST = """<html><head><title>First</title><script>var tracking = 1;</script></head><body>
<section data-field="body"><h1>First post</h1><p>Hello there. This is my first post.</p></section>
</body></html>"""

SECOND_POST = """<html><body>
<section data-field="body"><h1>Second post</h1><p>Another paragraph of my own words.</p></section>
</body></html>"""

DRAFT = """<html><body><section data-field="body"><p>Half written draft text.</p></section></body></html>"""


class FakeResponse:
    def __init__(self, body: bytes):
        self._body = body

    def read(self) -> bytes:
        return self._body

    def close(self) -> None:
        pass


class MediumExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmp = tempfile.TemporaryDirectory()
        cls.zip_path = Path(cls._tmp.name) / "export.zip"
        with zipfile.ZipFile(cls.zip_path, "w") as archive:
            archive.writestr("posts/2024-03-01_first-post-abc123.html", FIRST_POST)
            archive.writestr("posts/2024-04-10_second-post-def456.html", SECOND_POST)
            archive.writestr("posts/draft_unfinished-789.html", DRAFT)

    @classmethod
    def tearDownClass(cls) -> None:
        cls._tmp.cleanup()

    def test_medium_export_skips_drafts_and_dates_posts(self):
        found = medium.load_export(self.zip_path)
        self.assertEqual([p.date for p in found], ["2024-03-01", "2024-04-10"])
        self.assertEqual({p.origin for p in found}, {"medium_export"})
        self.assertEqual({p.platform for p in found}, {"medium"})
        joined = " ".join(p.text for p in found)
        self.assertIn("This is my first post.", joined)
        self.assertNotIn("Half written draft", joined)
        self.assertNotIn("tracking", joined)

    def test_export_without_posts_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.zip"
            with zipfile.ZipFile(empty, "w") as archive:
                archive.writestr("posts/draft_only.html", DRAFT)
            with self.assertRaises(ImportFailed):
                medium.load_export(empty)


class MediumFeedTests(unittest.TestCase):
    def setUp(self) -> None:
        self.feed = (FIXTURES / "feed.xml").read_text(encoding="utf-8")

    def test_feed_parses_items(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=self.feed) as fetch:
            found = medium.load_feed("https://medium.com/@sample-writer")
        fetch.assert_called_once_with("https://medium.com/feed/@sample-writer")
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0].date, "2024-11-05")
        self.assertEqual(found[0].origin, "medium_feed")
        self.assertIn("tomatoes failed again", found[0].text)
        self.assertNotIn("<p>", found[0].text)
        self.assertTrue(found[0].url.startswith("https://medium.com/@sample-writer/notes-on-a-quiet-garden"))

    def test_subdomain_profile_maps_to_same_feed(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=self.feed) as fetch:
            medium.load_feed("https://sample-writer.medium.com")
        fetch.assert_called_once_with("https://medium.com/feed/@sample-writer")

    def test_post_url_found_in_feed(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=self.feed):
            found = medium.load_post(
                "https://medium.com/@sample-writer/why-i-stopped-reading-badly-edited-newsletters-9f8e7d6c5b4a")
        self.assertEqual(len(found), 1)
        self.assertIn("counting the typos", found[0].text)

    def test_post_url_missing_from_feed_explains_options(self):
        with mock.patch("soundslikeme.importers.net.fetch", return_value=self.feed):
            with self.assertRaises(ImportFailed) as ctx:
                medium.load_post("https://medium.com/@sample-writer/an-old-story-000000000000")
        self.assertIn("export file or paste", str(ctx.exception))

    def test_bot_wall_raises_import_failed(self):
        page = b"<html><title>Just a moment...</title><div id='cf-chl-widget'></div></html>"
        with mock.patch("soundslikeme.importers.net.urlopen", return_value=FakeResponse(page)):
            with self.assertRaises(ImportFailed):
                medium.load_feed("https://medium.com/@someone")


class NetworkCliTests(TempHome):
    def test_network_failure_is_clean(self):
        with mock.patch("soundslikeme.importers.net.urlopen", side_effect=URLError("timeout")):
            code, out, err = run_cli("import", "https://medium.com/@someone")
        self.assertEqual(code, 1)
        self.assertIn("export", err.lower())
        self.assertNotIn("Traceback", err)
        self.assertEqual(read_jsonl(Store().posts), [])

    def test_feed_import_adds_pending_posts(self):
        feed = (FIXTURES / "feed.xml").read_bytes()
        with mock.patch("soundslikeme.importers.net.urlopen", return_value=FakeResponse(feed)):
            code, out, err = run_cli("import", "https://medium.com/@sample-writer")
        self.assertEqual(code, 0, err)
        self.assertIn("Added 2 posts.", out)
        rows = read_jsonl(Store().posts)
        self.assertEqual([r["status"] for r in rows], ["pending", "pending"])

    def test_x_url_network_failure_is_clean(self):
        with mock.patch("soundslikeme.importers.net.urlopen", side_effect=URLError("timeout")):
            code, _, err = run_cli("import", "https://x.com/someone/status/123")
        self.assertEqual(code, 1)
        self.assertIn("X archive", err)
        self.assertNotIn("Traceback", err)


class FileImportTests(TempHome):
    def test_txt_with_rules_splits_into_posts(self):
        path = self.home / "my-posts.txt"
        path.write_text("First post, all mine.\n---\nSecond post, also mine.\n", encoding="utf-8")
        found = files.load(path, "blog")
        self.assertEqual([p.text for p in found], ["First post, all mine.", "Second post, also mine."])
        self.assertEqual({p.origin for p in found}, {"file"})

    def test_md_without_rules_is_one_post(self):
        path = self.home / "essay.md"
        path.write_text("# Title\n\nA single essay body.\n", encoding="utf-8")
        found = files.load(path, "blog")
        self.assertEqual(len(found), 1)

    def test_html_drops_script_and_style(self):
        path = self.home / "page.html"
        path.write_text("<html><head><style>p{}</style></head><body><p>Visible words.</p>"
                        "<script>hidden()</script></body></html>", encoding="utf-8")
        found = files.load(path, "blog")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].text, "Visible words.")

    def test_paste_splits_on_rules(self):
        found = files.from_paste("one\n---\ntwo\n\n---\n", "linkedin")
        self.assertEqual([p.text for p in found], ["one", "two"])
        self.assertEqual({p.origin for p in found}, {"paste"})

    def test_import_file_requires_platform(self):
        path = self.home / "a.txt"
        path.write_text("hello there", encoding="utf-8")
        code, _, err = run_cli("import", str(path))
        self.assertEqual(code, 1)
        self.assertIn("--platform", err)

    def test_paste_from_stdin(self):
        code, out, err = run_cli("import", "-", "--platform", "linkedin", stdin="A post.\n---\nAnother.")
        self.assertEqual(code, 0, err)
        self.assertIn("Added 2 posts.", out)

    def test_missing_file_is_user_error(self):
        code, _, err = run_cli("import", str(self.home / "nope.txt"), "--platform", "blog")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)



def _corrupt_zip(path: Path, member: str) -> None:
    """A zip whose member data is damaged after the directory was written."""
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, "<html><body><section data-field=\"body\"><p>%s</p></section></body></html>"
                         % ("some words of text " * 200))
    raw = bytearray(path.read_bytes())
    start = raw.index(member.encode("ascii")) + len(member)
    for i in range(start + 4, start + 40):
        raw[i] ^= 0xFF
    path.write_bytes(bytes(raw))


class FinalWaveTests(unittest.TestCase):
    def test_corrupt_zip_member_is_import_failed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "export.zip"
            _corrupt_zip(path, "posts/2024-03-01_a-abc.html")
            with self.assertRaises(ImportFailed):
                medium.load_export(path)

    def test_fetch_catches_http_client_errors(self):
        import http.client
        from soundslikeme.importers import net
        for exc in (http.client.InvalidURL("bad url"), http.client.IncompleteRead(b"x"),
                    http.client.BadStatusLine("junk"), ValueError("bad"),
                    UnicodeEncodeError("ascii", "x", 0, 1, "bad")):
            with mock.patch("soundslikeme.importers.net.urlopen", side_effect=exc):
                with self.assertRaises(ImportFailed, msg=repr(exc)):
                    net.fetch("https://medium.com/feed/@a")

    def test_fetch_read_incomplete_is_import_failed(self):
        import http.client
        from soundslikeme.importers import net

        class Broken(FakeResponse):
            def read(self):
                raise http.client.IncompleteRead(b"x")

        with mock.patch("soundslikeme.importers.net.urlopen", return_value=Broken(b"")):
            with self.assertRaises(ImportFailed):
                net.fetch("https://medium.com/feed/@a")

    def test_username_is_percent_quoted(self):
        self.assertEqual(medium._username("https://medium.com/@\u540d\u524d"), "@%E5%90%8D%E5%89%8D")
        self.assertEqual(medium._username("https://medium.com/@a b/post"), "@a%20b")

    def test_non_ascii_profile_url_exits_1(self):
        with mock.patch("soundslikeme.importers.net.urlopen", side_effect=URLError("nope")) as m:
            code, _, err = run_cli("import", "https://medium.com/@\u540d\u524d")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)
        self.assertTrue(m.call_args[0][0].full_url.isascii())

    def test_invalid_url_import_exits_1(self):
        import http.client
        with mock.patch("soundslikeme.importers.net.urlopen", side_effect=http.client.InvalidURL("x")):
            code, _, err = run_cli("import", "https://medium.com/@a b")
        self.assertEqual(code, 1)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
