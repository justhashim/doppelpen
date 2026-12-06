"""Secret and PII redaction. Every match is replaced with [REDACTED:<kind>]."""
from __future__ import annotations

import re
from typing import Dict, Tuple

# Order matters: whole-structure matches (PEM, JWT, URLs) run before the
# generic token pattern so their contents are not partially replaced first.
_PEM = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+")
_URL = re.compile(r"https?://[^\s<>\"']+\?[^\s<>\"']*")
_URL_SECRET_QUERY = re.compile(r"token|key|secret|sig|auth", re.IGNORECASE)
_PREFIXED_KEY = re.compile(
    r"(?<![A-Za-z0-9])(?:sk-ant-|sk-|ghp_|gho_|github_pat_|xoxb-|xoxp-|AKIA|AIza)[A-Za-z0-9_\-]{10,}"
)
_LONG_TOKEN = re.compile(r"(?<![A-Za-z0-9_\-])[A-Za-z0-9_\-]{32,}(?![A-Za-z0-9_\-])")
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_PHONE_INTL = re.compile(r"\+\d[\d \-]{6,}\d")
_PHONE_LOCAL = re.compile(r"(?<![\w.])\d(?:[ \-]?\d){9,}(?!\w)")


def _redact_url(match: re.Match) -> str:
    query = match.group(0).split("?", 1)[1]
    if _URL_SECRET_QUERY.search(query):
        return "[REDACTED:url]"
    return match.group(0)


def _redact_long_token(match: re.Match) -> str:
    token = match.group(0)
    if re.search(r"[A-Za-z]", token) and re.search(r"[0-9]", token):
        return "[REDACTED:key]"
    return token


def redact(text: str) -> Tuple[str, Dict[str, int]]:
    """Return (redacted text, count of replacements per kind). Kinds with 0 hits are omitted."""
    counts: Dict[str, int] = {}

    def sub(pattern: re.Pattern, kind: str, repl, src: str) -> str:
        def wrapped(m: re.Match) -> str:
            out = repl(m) if callable(repl) else repl
            if out.startswith("[REDACTED:"):
                counts[kind] = counts.get(kind, 0) + 1
            return out

        return pattern.sub(wrapped, src)

    text = sub(_PEM, "private_key", "[REDACTED:private_key]", text)
    text = sub(_JWT, "jwt", "[REDACTED:jwt]", text)
    text = sub(_URL, "url", _redact_url, text)
    text = sub(_PREFIXED_KEY, "key", "[REDACTED:key]", text)
    text = sub(_LONG_TOKEN, "key", _redact_long_token, text)
    text = sub(_EMAIL, "email", "[REDACTED:email]", text)
    text = sub(_PHONE_INTL, "phone", "[REDACTED:phone]", text)
    text = sub(_PHONE_LOCAL, "phone", "[REDACTED:phone]", text)
    return text, counts
