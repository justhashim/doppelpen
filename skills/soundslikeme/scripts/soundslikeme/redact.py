"""Secret and PII redaction. Every match is replaced with [REDACTED:<kind>]."""
from __future__ import annotations

import re
from typing import Callable, Dict, Tuple, Union

_PEM = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----"
    r"(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY(?: BLOCK)?-----|[\s\S]*?(?=\n[ \t]*\n|\Z))"
)
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]*")
_SLACK_HOOK = re.compile(r"https://hooks\.slack\.com/services/[^\s<>\"']+")
_URL = re.compile(r"https?://[^\s<>\"']+")
_URL_SECRET = re.compile(r"token|key|secret|sig|auth", re.IGNORECASE)
_ASSIGN = re.compile(
    r"(?<![A-Za-z])(password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key)(?![A-Za-z])"
    r"(['\"]?\s*[:=]\s*['\"]?)([^\s'\"&,;]{4,})",
    re.IGNORECASE,
)
_PREFIXED_KEY = re.compile(
    r"(?<![A-Za-z0-9])(?:sk-ant-|sk-|ghp_|gho_|github_pat_|xoxb-|xoxp-|AKIA|AIza)[A-Za-z0-9_\-]{10,}"
)
_LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{32,}(?![A-Za-z0-9_\-])")
_BASE64 = re.compile(r"(?<![A-Za-z0-9/+=_\-])[A-Za-z0-9/+=_\-]{40,}(?![A-Za-z0-9/+=_\-])")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_INTL = re.compile(r"\+\d[\d ().\-]{6,}\d")
_PHONE_LOCAL = re.compile(
    r"(?<![\w.])(?:\(\d{3}\)[ .\-]?\d{3}[ .\-]\d{4}|\d{3}\.\d{3}\.\d{4}|\d(?:[ \-]?\d){9,})(?!\w)"
)

Repl = Union[str, Callable[[re.Match], str]]


def _redact_url(match: re.Match) -> str:
    url = match.group(0)
    cut = [i for i in (url.find("?"), url.find("#")) if i != -1]
    if cut and _URL_SECRET.search(url[min(cut):]):
        return "[REDACTED:url]"
    return url


def _redact_assign(match: re.Match) -> str:
    return match.group(1) + match.group(2) + "[REDACTED:key]"


def _redact_long_token(match: re.Match) -> str:
    token = match.group(0)
    if re.search(r"[A-Za-z]", token) and re.search(r"[0-9]", token):
        return "[REDACTED:key]"
    return token


def _apply(text: str, counts: Dict[str, int], pattern: re.Pattern, kind: str, repl: Repl) -> str:
    def sub(match: re.Match) -> str:
        out = repl(match) if callable(repl) else repl
        if out != match.group(0):
            counts[kind] = counts.get(kind, 0) + 1
        return out

    return pattern.sub(sub, text)


def redact(text: str) -> Tuple[str, Dict[str, int]]:
    """Return (redacted text, count of replacements per kind). Kinds with 0 hits are omitted."""
    counts: Dict[str, int] = {}
    # Order matters: whole structures (PEM, JWT, URLs) run before the generic
    # token patterns so their contents are not partially replaced first.
    rules = [
        (_PEM, "private_key", "[REDACTED:private_key]"),
        (_JWT, "jwt", "[REDACTED:jwt]"),
        (_SLACK_HOOK, "url", "[REDACTED:url]"),
        (_URL, "url", _redact_url),
        (_ASSIGN, "key", _redact_assign),
        (_PREFIXED_KEY, "key", "[REDACTED:key]"),
        (_LONG_TOKEN, "key", _redact_long_token),
        (_BASE64, "key", _redact_long_token),
        (_EMAIL, "email", "[REDACTED:email]"),
        (_PHONE_INTL, "phone", "[REDACTED:phone]"),
        (_PHONE_LOCAL, "phone", "[REDACTED:phone]"),
    ]
    for pattern, kind, repl in rules:
        text = _apply(text, counts, pattern, kind, repl)
    return text, counts
