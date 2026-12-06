"""Voice stats (measurable habits) and humour dosage for the user's writing."""
from __future__ import annotations

import math
import re
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from .errors import UserError
from .filters import stopwords
from .posts import confirmed
from .store import Store, read_jsonl, write_json, write_jsonl
from .text import split_sentences, words

PHRASES_PATH = Path(__file__).parent / "data" / "ai_phrases.txt"
HUMOR_POSITIONS = ("opener", "middle", "last")
SLANG = ("idk", "tbh", "ngl", "lol", "lmao", "imo", "btw", "gonna", "kinda", "ok", "bro")
TOP_WORDS = 20
TOP_OPENERS = 10
MIN_WORD_LEN = 3

_EM_DASH = "—"
_ELLIPSIS = re.compile(r"\.\.\.|…")
_PARAGRAPH_BREAK = re.compile(r"\n\s*\n")
# Main emoji blocks: Misc Symbols and Dingbats, Emoticons, Misc Symbols and Pictographs,
# Transport and Map, Supplemental Symbols and Pictographs, Symbols and Pictographs Extended-A,
# and regional indicator letters (flags). Simple range match, not full grapheme handling.
# URLs are removed before any counting so that "https", "www" and domain parts never count as words.
# Sentence and paragraph lengths are measured on the same URL-free text.
_URL = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_EMOJI = re.compile("[☀-➿\U0001F300-\U0001FAFF\U0001F1E6-\U0001F1FF]")


def load_phrases() -> List[str]:
    lines = PHRASES_PATH.read_text(encoding="utf-8").splitlines()
    return [line.strip().lower() for line in lines if line.strip() and not line.startswith("#")]


def _percentile(sorted_values: List[int], pct: int) -> int:
    """Nearest-rank percentile. Empty input gives 0."""
    if not sorted_values:
        return 0
    rank = math.ceil(pct / 100.0 * len(sorted_values))
    return sorted_values[max(rank, 1) - 1]


def _per_1k(count: int, total_words: int) -> float:
    if total_words == 0:
        return 0.0
    return round(count * 1000 / total_words, 2)


def _tokens(text: str) -> List[str]:
    """Lowercase word tokens with curly apostrophes folded to straight ones."""
    return [w.lower().replace("’", "'") for w in words(text)]


def _phrase_hits(texts: Iterable[str], phrases: List[str]) -> Dict[str, int]:
    """Count occurrences of each phrase as whole-word token runs."""
    haystack = " " + " ".join(" ".join(_tokens(t)) for t in texts) + " "
    counts: Dict[str, int] = {}
    for phrase in phrases:
        needle = " " + " ".join(_tokens(phrase)) + " "
        counts[phrase] = haystack.count(needle)
    return counts


def block(texts: List[str]) -> Dict[str, Any]:
    """Voice stats for a list of messages or posts. Empty input gives zeros."""
    texts = [_URL.sub(" ", text) for text in texts]
    sentence_lengths: List[int] = []
    paragraph_lengths: List[int] = []
    starts: List[str] = []
    total_words = 0
    em_dash = semicolon = exclamation = question = ellipsis = emoji = 0
    word_counts: Counter = Counter()
    openers: Counter = Counter()
    slang_counts = {term: 0 for term in SLANG}
    all_tokens: List[str] = []

    for text in texts:
        tokens = _tokens(text)
        all_tokens.extend(tokens)
        total_words += len(tokens)
        if tokens:
            openers[tokens[0]] += 1
        for token in tokens:
            if token in slang_counts:
                slang_counts[token] += 1
            if len(token) >= MIN_WORD_LEN and token not in stopwords():
                word_counts[token] += 1

        em_dash += text.count(_EM_DASH)
        semicolon += text.count(";")
        exclamation += text.count("!")
        question += text.count("?")
        ellipsis += len(_ELLIPSIS.findall(text))
        emoji += len(_EMOJI.findall(text))

        for paragraph in _PARAGRAPH_BREAK.split(text):
            sentences = split_sentences(paragraph)
            if sentences:
                paragraph_lengths.append(len(sentences))
        for sentence in split_sentences(text):
            n = len(words(sentence))
            if n:
                sentence_lengths.append(n)
                starts.append(sentence)

    sentence_lengths.sort()
    paragraph_lengths.sort()
    lowercase_starts = sum(1 for s in starts if s[0].islower())
    phrases = load_phrases()
    hits = _phrase_hits(texts, phrases)

    return {
        "messages": len(texts),
        "words": total_words,
        "sentence_len": {
            "p10": _percentile(sentence_lengths, 10),
            "p50": _percentile(sentence_lengths, 50),
            "p90": _percentile(sentence_lengths, 90),
        },
        "para_len": {
            "p50": _percentile(paragraph_lengths, 50),
            "p90": _percentile(paragraph_lengths, 90),
        },
        "per_1k_words": {
            "em_dash": _per_1k(em_dash, total_words),
            "semicolon": _per_1k(semicolon, total_words),
            "exclamation": _per_1k(exclamation, total_words),
            "question": _per_1k(question, total_words),
            "ellipsis": _per_1k(ellipsis, total_words),
            "emoji": _per_1k(emoji, total_words),
        },
        "lowercase_start_ratio": round(lowercase_starts / len(starts), 3) if starts else 0,
        "top_words": [[w, c] for w, c in sorted(word_counts.items(), key=lambda kv: (-kv[1], kv[0]))
                      [:TOP_WORDS]],
        "openers": [[w, c] for w, c in sorted(openers.items(), key=lambda kv: (-kv[1], kv[0]))
                    [:TOP_OPENERS]],
        "slang": slang_counts,
        "never_used": [phrase for phrase in phrases if hits.get(phrase, 0) == 0],
    }


def record_humor(store: Store, post_id: str, jokes: int, where: List[str]) -> None:
    """Store a humour note for one confirmed post. Recording the same post again replaces it."""
    bad = [w for w in where if w not in HUMOR_POSITIONS]
    if bad:
        raise UserError("unknown position: %s. Choose from: %s"
                        % (", ".join(bad), ", ".join(HUMOR_POSITIONS)))
    if jokes < 0:
        raise UserError("--jokes must be 0 or more")
    platform = None
    for row in read_jsonl(store.posts):
        if row.get("id") == post_id:
            platform = row.get("platform")
            break
    rows = [row for row in read_jsonl(store.humor) if row.get("post_id") != post_id]
    rows.append({"post_id": post_id, "platform": platform, "jokes": jokes,
                 "where": sorted(set(where))})
    write_jsonl(store.humor, rows)


def humor_summary(store: Store, platform: Optional[str]) -> Dict[str, Any]:
    rows = [row for row in read_jsonl(store.humor)
            if platform is None or row.get("platform") == platform]
    counts = [int(row.get("jokes", 0)) for row in rows]
    positions = {name: 0 for name in HUMOR_POSITIONS}
    for row in rows:
        for name in row.get("where", []):
            if name in positions:
                positions[name] += 1
    post_text = {row.get("id"): str(row.get("text", ""))
                 for row in read_jsonl(store.posts)}
    annotated_words = sum(len(words(post_text.get(row.get("post_id"), ""))) for row in rows)
    total_jokes = sum(counts)
    return {
        "posts_annotated": len(rows),
        "jokes_per_post_mean": round(total_jokes / len(counts), 2) if counts else 0.0,
        "jokes_per_post_max": max(counts) if counts else 0,
        "jokes_per_100_words": (round(100 * total_jokes / annotated_words, 2)
                                if annotated_words else 0.0),
        "positions": positions,
    }


def build(store: Store) -> Dict[str, Any]:
    """Recompute every stats block from chat samples and confirmed posts, and write store.stats."""
    chat_texts = [str(row.get("text", "")) for row in read_jsonl(store.prompts)]
    posts_by_platform: Dict[str, List[str]] = {}
    for post in confirmed(store):
        posts_by_platform.setdefault(post.platform, []).append(post.text)
    humor = {"all": humor_summary(store, None)}
    for name in sorted(posts_by_platform):
        humor[name] = humor_summary(store, name)
    result = {
        "version": 1,
        "chat": block(chat_texts),
        "platforms": {name: block(texts) for name, texts in sorted(posts_by_platform.items())},
        "humor": humor,
    }
    write_json(store.stats, result)
    return result
