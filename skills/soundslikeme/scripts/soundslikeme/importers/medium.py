"""Medium: export zip, public profile feed, and single posts found in that feed."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
import zipfile
import zlib
from email.utils import parsedate_to_datetime
from pathlib import Path, PurePosixPath
from typing import List, Optional
from urllib.parse import quote, urlparse

from . import ImportFailed, Post, make_post, net
from .files import html_to_text

PLATFORM = "medium"
_CONTENT_NS = "{http://purl.org/rss/1.0/modules/content/}"
_DATE_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_ZIP_READ_ERRORS = (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, EOFError)
_FALLBACK_HINT = "Use Medium's export file or paste the text instead."


def _host(url: str) -> str:
    host = (urlparse(url.strip()).hostname or "").lower()
    return host[len("www."):] if host.startswith("www.") else host


def is_medium_url(url: str) -> bool:
    host = _host(url)
    return host == "medium.com" or host.endswith(".medium.com")


def _segments(url: str) -> List[str]:
    return [part for part in urlparse(url.strip()).path.split("/") if part]


def is_post_url(url: str) -> bool:
    """medium.com/@user/slug, or user.medium.com/slug. Profiles have no path after the user."""
    segments = _segments(url)
    if _host(url) == "medium.com":
        return len(segments) >= 2 and segments[0].startswith("@")
    return bool(segments)


def _username(url: str) -> str:
    host = _host(url)
    segments = _segments(url)
    if host == "medium.com" and segments and segments[0].startswith("@"):
        return "@" + quote(segments[0][1:], safe="%")
    if host.endswith(".medium.com"):
        return "@" + quote(host[: -len(".medium.com")], safe="%")
    raise ImportFailed("Use a Medium profile link like https://medium.com/@name, or a post link.")


def _fetch(url: str) -> str:
    try:
        return net.fetch(url)
    except ImportFailed as exc:
        raise ImportFailed("%s %s" % (exc, _FALLBACK_HINT))


def _date_from_prefix(name: str) -> Optional[str]:
    match = _DATE_PREFIX.match(name)
    return match.group(1) if match else None


def load_export(zip_path: Path) -> List[Post]:
    try:
        archive = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError):
        raise ImportFailed("%s isn't a readable zip file." % Path(zip_path).name)
    posts: List[Post] = []
    with archive:
        for name in sorted(archive.namelist()):
            pure = PurePosixPath(name)
            if pure.parent.name != "posts" or pure.suffix.lower() not in (".html", ".htm"):
                continue
            if pure.name.startswith("draft_"):
                continue
            try:
                html = archive.read(name).decode("utf-8", errors="replace")
            except _ZIP_READ_ERRORS:
                raise ImportFailed("%s has a damaged file inside (%s)." % (Path(zip_path).name, pure.name))
            text = html_to_text(html, body_section=True)
            if text.strip():
                posts.append(make_post(PLATFORM, text, origin="medium_export",
                                       date=_date_from_prefix(pure.name)))
    if not posts:
        raise ImportFailed("no published posts found in that Medium export.")
    return posts


def _feed_items(xml_text: str) -> List[Post]:
    try:
        root = ET.fromstring(xml_text.encode("utf-8"))
    except ET.ParseError:
        raise ImportFailed("the Medium feed couldn't be read. " + _FALLBACK_HINT)
    posts: List[Post] = []
    for item in root.iter("item"):
        encoded = item.find(_CONTENT_NS + "encoded")
        if encoded is None or not (encoded.text or "").strip():
            continue
        text = html_to_text(encoded.text)
        if not text:
            continue
        date = None
        pub = (item.findtext("pubDate") or "").strip()
        if pub:
            try:
                date = parsedate_to_datetime(pub).date().isoformat()
            except (TypeError, ValueError):
                date = None
        link = (item.findtext("link") or "").strip() or None
        posts.append(make_post(PLATFORM, text, origin="medium_feed", date=date, url=link))
    return posts


def load_feed(profile_url: str) -> List[Post]:
    feed_url = "https://medium.com/feed/" + _username(profile_url)
    posts = _feed_items(_fetch(feed_url))
    if not posts:
        raise ImportFailed("no posts found in that Medium feed. " + _FALLBACK_HINT)
    return posts


def _normal(url: str) -> str:
    parsed = urlparse(url.strip())
    return "%s%s" % (parsed.hostname or "", parsed.path.rstrip("/"))


def load_post(post_url: str) -> List[Post]:
    wanted = _normal(post_url)
    segments = _segments(post_url)
    slug = segments[-1] if segments else ""
    items = _feed_items(_fetch("https://medium.com/feed/" + _username(post_url)))
    for post in items:
        if post.url and (_normal(post.url) == wanted or _segments(post.url)[-1:] == [slug]):
            return [post]
    raise ImportFailed("that post isn't in the author's recent feed. Medium only shares "
                       "your latest posts this way. Use Medium's export file or paste the text.")
