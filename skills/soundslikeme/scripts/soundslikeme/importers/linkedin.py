"""LinkedIn: the data export (Shares.csv, or the zip holding it)."""
from __future__ import annotations

import csv
import io
import re
import zipfile
import zlib
from pathlib import Path
from typing import Dict, List, Optional

from . import ImportFailed, Post, make_post

PLATFORM = "linkedin"
_SHARES_NAME = "shares.csv"
_DATE_PREFIX = re.compile(r"^(\d{4}-\d{2}-\d{2})")
_COLUMNS = ("date", "sharelink", "sharecommentary")


def _csv_text(path: Path) -> str:
    if path.suffix.lower() != ".zip":
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise ImportFailed("could not read %s: %s" % (path.name, exc.strerror or exc))
    else:
        try:
            archive = zipfile.ZipFile(path)
        except (zipfile.BadZipFile, OSError):
            raise ImportFailed("%s isn't a readable zip file." % path.name)
        with archive:
            names = [name for name in archive.namelist()
                     if name.rsplit("/", 1)[-1].lower() == _SHARES_NAME]
            if not names:
                raise ImportFailed("no Shares.csv found in %s." % path.name)
            try:
                raw = archive.read(names[0])
            except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, OSError, EOFError):
                raise ImportFailed("%s has a damaged Shares.csv inside." % path.name)
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ImportFailed("%s isn't UTF-8 text." % path.name)


def _columns(header: List[str]) -> Dict[str, str]:
    """Map the wanted column names, matched case-insensitively, to the file's own header names."""
    found = {name.strip().lower(): name for name in header if name}
    missing = [col for col in _COLUMNS if col not in found]
    if missing:
        raise ImportFailed("this LinkedIn export has no %s column. Use the Shares.csv from your "
                           "LinkedIn data export, or paste the text." % " / ".join(missing))
    return {col: found[col] for col in _COLUMNS}


def load_export(path: Path) -> List[Post]:
    """Your shared posts from a LinkedIn export. Shares with no commentary (plain reposts) are skipped."""
    path = Path(path)
    reader = csv.DictReader(io.StringIO(_csv_text(path), newline=""))
    cols = _columns(reader.fieldnames or [])
    posts: List[Post] = []
    for row in reader:
        text = (row.get(cols["sharecommentary"]) or "").strip()
        if not text:
            continue
        raw_date = (row.get(cols["date"]) or "").strip()
        match = _DATE_PREFIX.match(raw_date)
        date: Optional[str] = match.group(1) if match else None
        link = (row.get(cols["sharelink"]) or "").strip() or None
        posts.append(make_post(PLATFORM, text, origin="linkedin_export", date=date, url=link))
    if not posts:
        raise ImportFailed("no posts with text found in that LinkedIn export.")
    return posts
