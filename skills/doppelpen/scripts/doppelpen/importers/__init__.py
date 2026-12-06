from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Optional

from ..text import normalize


PLATFORMS = ("linkedin", "x", "medium", "blog", "chat")


@dataclass
class Post:
    id: str
    platform: str
    text: str
    date: Optional[str]
    url: Optional[str]
    origin: str  # file | paste | medium_export | medium_feed | x_archive | x_url | linkedin_export


class ImportFailed(Exception):
    """An import source could not be read. The message is shown to the user."""


def post_id(platform: str, text: str) -> str:
    digest = hashlib.sha1((platform + "\n" + normalize(text)).encode("utf-8")).hexdigest()
    return digest[:12]


def make_post(platform: str, text: str, origin: str,
              date: Optional[str] = None, url: Optional[str] = None) -> Post:
    text = text.strip()
    return Post(id=post_id(platform, text), platform=platform, text=text,
                date=date, url=url, origin=origin)
