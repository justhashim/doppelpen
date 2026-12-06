"""X (Twitter): the account archive (tweets.js, or the zip holding it) and single post links via oEmbed."""
from __future__ import annotations

import html
import json
import re
import zipfile
import zlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlencode, urlparse

from ..text import words
from . import ImportFailed, Post, make_post, net
from .files import html_to_text

PLATFORM = "x"
OEMBED_URL = "https://publish.twitter.com/oembed"
_HOSTS = ("x.com", "twitter.com")
_TWEET_NAMES = ("tweets.js", "tweet.js")
_PREFIX = re.compile(r"^\s*window\.YTD\.tweets?\.part\d+\s*=\s*")
_MENTIONS = re.compile(r"^(?:@\w+\s+)+")
_PARAGRAPH = re.compile(r"<p\b[^>]*>(.*?)</p>", re.DOTALL | re.IGNORECASE)
_STATUS_PATH = re.compile(r"^/(?:[^/]+|i/web)/status(?:es)?/(\d+)")
_CREATED = "%a %b %d %H:%M:%S %z %Y"
_MIN_WORDS = 4
_FALLBACK_HINT = "Use your X archive or paste the text instead."


def _is_x_host(host: str) -> bool:
    return any(host == h or host.endswith("." + h) for h in _HOSTS)


def _archive_text(path: Path) -> str:
    if path.suffix.lower() != ".zip":
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise ImportFailed("%s isn't UTF-8 text." % path.name)
        except OSError as exc:
            raise ImportFailed("could not read %s: %s" % (path.name, exc.strerror or exc))
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise ImportFailed("%s isn't a readable zip file." % path.name)
    with archive:
        for name in archive.namelist():
            if name.rsplit("/", 1)[-1].lower() in _TWEET_NAMES:
                try:
                    return archive.read(name).decode("utf-8", errors="replace")
                except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, EOFError):
                    raise ImportFailed("%s has a damaged %s inside." % (path.name, name.rsplit("/", 1)[-1]))
    raise ImportFailed("no tweets.js found in %s." % path.name)


def _date(created: Any) -> Optional[str]:
    try:
        return datetime.strptime(str(created), _CREATED).date().isoformat()
    except ValueError:
        return None


def _clean(text: str) -> Optional[str]:
    """Un-escape entities, drop leading @mentions. None when the tweet is too short to use."""
    text = html.unescape(text)
    text = _MENTIONS.sub("", text).strip()
    if len(words(text)) < _MIN_WORDS:
        return None
    return text


def load_archive(path: Path) -> List[Post]:
    """Own tweets from an X archive zip or a tweets.js file. Retweets and very short tweets are skipped."""
    path = Path(path)
    body = _PREFIX.sub("", _archive_text(path), count=1)
    try:
        rows = json.loads(body)
    except ValueError:
        raise ImportFailed("%s isn't a readable X tweets file." % path.name)
    if not isinstance(rows, list):
        raise ImportFailed("%s isn't a readable X tweets file." % path.name)
    posts: List[Post] = []
    for row in rows:
        tweet = row.get("tweet", row) if isinstance(row, dict) else None
        if not isinstance(tweet, dict):
            continue
        raw = str(tweet.get("full_text") or "")
        if not raw or raw.startswith("RT @"):
            continue
        text = _clean(raw)
        if text is None:
            continue
        tweet_id = str(tweet.get("id_str") or "")
        url = "https://x.com/i/web/status/%s" % tweet_id if tweet_id else None
        posts.append(make_post(PLATFORM, text, origin="x_archive",
                               date=_date(tweet.get("created_at")), url=url))
    if not posts:
        raise ImportFailed("no usable tweets found in %s." % path.name)
    return posts


def _status_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in ("http", "https") or not _is_x_host(host):
        raise ImportFailed("only x.com or twitter.com post links can be imported from a URL. "
                           "For other sites, save the text to a file or paste it with -.")
    if not _STATUS_PATH.match(parsed.path):
        raise ImportFailed("that isn't an X post link. Use a link like https://x.com/name/status/123.")
    return url.strip()


def _embed_text(html_fragment: str) -> str:
    match = _PARAGRAPH.search(html_fragment)
    if not match:
        return ""
    return html_to_text(match.group(1))


def load_url(url: str) -> List[Post]:
    """One public post, via X's oEmbed endpoint. Failures point the user at the archive or paste."""
    post_url = _status_url(url)
    query = urlencode({"url": post_url, "omit_script": "1"})
    try:
        payload = json.loads(net.fetch("%s?%s" % (OEMBED_URL, query)))
    except (ImportFailed, ValueError, TypeError) as exc:
        detail = str(exc) if isinstance(exc, ImportFailed) else "the reply wasn't readable"
        raise ImportFailed("could not load that X post (%s). %s" % (detail, _FALLBACK_HINT))
    text = _embed_text(str(payload.get("html") or "")) if isinstance(payload, dict) else ""
    if not text:
        raise ImportFailed("no post text found at that X link. " + _FALLBACK_HINT)
    return [make_post(PLATFORM, text, origin="x_url", url=post_url)]
