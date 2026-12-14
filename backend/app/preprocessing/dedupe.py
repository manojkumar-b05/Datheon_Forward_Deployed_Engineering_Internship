import hashlib
import re


def _norm_hash(text: str) -> str:
    return hashlib.sha1(re.sub(r"\W+", " ", text.lower()).strip().encode()).hexdigest()


def dedupe_chunks(chunks: list) -> tuple[list, int]:
    """Drop chunks whose normalized text duplicates an earlier chunk of the same document."""
    seen, unique = set(), []
    for c in chunks:
        h = _norm_hash(c.text)
        if h in seen:
            continue
        seen.add(h)
        unique.append(c)
    # re-number so chunk indices/ids stay contiguous
    for i, c in enumerate(unique):
        c.chunk_index = i
        c.chunk_id = f"{c.document_id}::{i:04d}"
    return unique, len(chunks) - len(unique)
