import re

_TOKEN_RE = re.compile(r"\w+|[^\w\s]")
_SENT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(\[])")
WORDPIECE_FACTOR = 1.3  # conservative: WordPiece yields ~1.2-1.4x more tokens than words/punctuation


def estimate_tokens(text: str) -> int:
    """Cheap tokenizer-free estimate (avoids loading a tokenizer just for chunking)."""
    return int(len(_TOKEN_RE.findall(text)) * WORDPIECE_FACTOR) + 1


def split_sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_RE.split(text) if s.strip()]


def split_long(text: str, max_tokens: int) -> list[str]:
    """Hard-split an oversized unit on word boundaries."""
    pieces, cur, run = [], [], 0
    for w in text.split():
        raw = len(_TOKEN_RE.findall(w))
        if cur and int((run + raw) * WORDPIECE_FACTOR) + 1 > max_tokens:
            pieces.append(" ".join(cur))
            cur, run = [], 0
        cur.append(w)
        run += raw
    if cur:
        pieces.append(" ".join(cur))
    return pieces
