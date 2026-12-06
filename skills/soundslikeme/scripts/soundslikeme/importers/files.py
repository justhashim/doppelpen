"""Plain text, Markdown and HTML files, and pasted text."""
from __future__ import annotations

import re
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Tuple

from . import ImportFailed, Post, make_post

_TEXT_SUFFIXES = (".txt", ".md")
_HTML_SUFFIXES = (".html", ".htm")
_BLOCK_TAGS = frozenset({
    "p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "ul", "ol", "blockquote",
    "section", "article", "pre", "tr", "hr", "figure", "figcaption",
})
_DROP_TAGS = frozenset({"script", "style"})
_SPACES = re.compile(r"[ \t\r\f\v]+")


class _Collector(HTMLParser):
    """Collects text chunks tagged with whether they sit inside body / data-field=body."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        # each chunk: (text, inside_body_section, inside_body)
        self.chunks: List[Tuple[str, bool, bool]] = []
        self.saw_body = False
        self._drop = 0
        self._body = 0
        self._sections: List[bool] = []
        self._body_sections = 0

    def _emit(self, text: str) -> None:
        self.chunks.append((text, self._body_sections > 0, self._body > 0))

    def handle_starttag(self, tag, attrs):
        if tag in _DROP_TAGS:
            self._drop += 1
        elif tag == "body":
            self._body += 1
            self.saw_body = True
        elif tag == "section":
            flag = dict(attrs).get("data-field") == "body"
            self._sections.append(flag)
            if flag:
                self._body_sections += 1
        if tag in _BLOCK_TAGS:
            self._emit("\n\n")
        elif tag == "br":
            self._emit("\n")

    def handle_endtag(self, tag):
        if tag in _DROP_TAGS:
            self._drop = max(0, self._drop - 1)
        elif tag == "body":
            self._body = max(0, self._body - 1)
        elif tag == "section" and self._sections:
            if self._sections.pop():
                self._body_sections -= 1
        if tag in _BLOCK_TAGS:
            self._emit("\n\n")

    def handle_data(self, data):
        if not self._drop:
            self._emit(data)


def _tidy(text: str) -> str:
    lines = [_SPACES.sub(" ", line).strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def html_to_text(html: str, body_section: bool = False) -> str:
    """Visible text of an HTML document. With body_section, prefer <section data-field="body">."""
    collector = _Collector()
    collector.feed(html)
    collector.close()
    picked: List[str] = []
    if body_section:
        picked = [text for text, in_section, _ in collector.chunks if in_section]
    if not picked and collector.saw_body:
        picked = [text for text, _, in_body in collector.chunks if in_body]
    if not picked:
        picked = [text for text, _, _ in collector.chunks]
    return _tidy("".join(picked))


def split_on_rules(text: str) -> List[str]:
    """Split on lines that are exactly '---'. Blank pieces are dropped."""
    pieces: List[str] = []
    current: List[str] = []
    for line in text.splitlines():
        if line.strip() == "---":
            pieces.append("\n".join(current))
            current = []
        else:
            current.append(line)
    pieces.append("\n".join(current))
    return [piece.strip() for piece in pieces if piece.strip()]


def load(path: Path, platform: str) -> List[Post]:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix not in _TEXT_SUFFIXES + _HTML_SUFFIXES:
        raise ImportFailed("%s: unsupported file type. Use .txt, .md or .html, "
                           "or paste the text with -." % path.name)
    try:
        raw = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ImportFailed("%s isn't UTF-8 text." % path.name)
    except OSError as exc:
        raise ImportFailed("could not read %s: %s" % (path.name, exc.strerror or exc))
    if suffix in _HTML_SUFFIXES:
        pieces = [html_to_text(raw)]
    else:
        pieces = split_on_rules(raw)
    posts = [make_post(platform, text, origin="file") for text in pieces if text.strip()]
    if not posts:
        raise ImportFailed("no text found in %s." % path.name)
    return posts


def from_paste(text: str, platform: str) -> List[Post]:
    posts = [make_post(platform, piece, origin="paste") for piece in split_on_rules(text)]
    if not posts:
        raise ImportFailed("no text was pasted.")
    return posts
