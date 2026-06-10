from __future__ import annotations

import html
import re
from html.parser import HTMLParser
from typing import Iterable

_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_HTML_RE = re.compile(r"<[^>]+>")
_NON_WORD_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")


class _HTMLTextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._parts: list[str] = []

    def handle_data(self, data: str) -> None:
        chunk = data.strip()
        if chunk:
            self._parts.append(chunk)

    def get_text(self) -> str:
        return " ".join(self._parts)


def plain_text_from_html(text: str, *, max_len: int | None = None) -> str:
    if not text:
        return ""
    raw = html.unescape(text.strip())
    if "<" in raw and ">" in raw:
        parser = _HTMLTextExtractor()
        try:
            parser.feed(raw)
            parser.close()
            raw = parser.get_text() or _HTML_RE.sub(" ", raw)
        except Exception:
            raw = _HTML_RE.sub(" ", raw)
    else:
        raw = _HTML_RE.sub(" ", raw)
    raw = _SPACE_RE.sub(" ", raw).strip()
    if max_len is not None and len(raw) > max_len:
        cut = raw[:max_len].rsplit(" ", 1)[0]
        return f"{cut}…" if cut else raw[:max_len] + "…"
    return raw


def clean_text(text: str) -> str:
    t = text.strip()
    if not t:
        return ""
    t = _HTML_RE.sub(" ", t)
    t = _URL_RE.sub(" ", t)
    t = t.lower()
    t = _NON_WORD_RE.sub(" ", t)
    t = _SPACE_RE.sub(" ", t).strip()
    return t


def tokenize(text: str, *, max_tokens: int = 128) -> list[str]:
    cleaned = clean_text(text)
    if not cleaned:
        return []
    tokens = cleaned.split()
    if len(tokens) > max_tokens:
        return tokens[:max_tokens]
    return tokens


def build_vocab(token_lists: Iterable[list[str]], *, min_freq: int = 2, max_vocab: int = 8000) -> dict[str, int]:
    freq: dict[str, int] = {}
    for tokens in token_lists:
        for tok in tokens:
            freq[tok] = freq.get(tok, 0) + 1

    vocab: dict[str, int] = {"<pad>": 0, "<unk>": 1}
    for word, count in sorted(freq.items(), key=lambda x: (-x[1], x[0])):
        if count < min_freq:
            continue
        if len(vocab) >= max_vocab:
            break
        vocab[word] = len(vocab)
    return vocab


def encode_tokens(tokens: list[str], vocab: dict[str, int], *, max_len: int) -> list[int]:
    unk = vocab.get("<unk>", 1)
    pad = vocab.get("<pad>", 0)
    ids = [vocab.get(t, unk) for t in tokens[:max_len]]
    if len(ids) < max_len:
        ids.extend([pad] * (max_len - len(ids)))
    return ids
