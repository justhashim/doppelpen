"""The only network code in soundslikeme: one public GET, nothing else."""
from __future__ import annotations

import http.client
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .. import __version__
from . import ImportFailed

TIMEOUT_SECONDS = 15
BOT_WALL_MARKERS = ("cf-chl", "Just a moment")


def fetch(url: str) -> str:
    request = Request(url, headers={"User-Agent": "soundslikeme/%s" % __version__})
    try:
        response = urlopen(request, timeout=TIMEOUT_SECONDS)
    except HTTPError as exc:
        raise ImportFailed("%s returned HTTP %d." % (url, exc.code))
    except (OSError, http.client.HTTPException, ValueError) as exc:
        # URLError, socket timeouts, InvalidURL/BadStatusLine, UnicodeError (a ValueError)
        raise ImportFailed("could not reach %s (%s)." % (url, exc.__class__.__name__))
    try:
        body = response.read()
    except (OSError, http.client.HTTPException) as exc:
        raise ImportFailed("could not read %s (%s)." % (url, exc.__class__.__name__))
    finally:
        response.close()
    text = body if isinstance(body, str) else body.decode("utf-8", errors="replace")
    if any(marker in text for marker in BOT_WALL_MARKERS):
        raise ImportFailed("%s showed a bot check page instead of the text." % url)
    return text
