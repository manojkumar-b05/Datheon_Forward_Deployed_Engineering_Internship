import numpy as np
import pytest

from app.chunking.chunker import Chunker
from app.chunking.tokens import estimate_tokens
from app.ingestion.extractors.base import Segment
from app.preprocessing.cleaner import clean_segments, normalize_text
from app.preprocessing.dedupe import dedupe_chunks


def test_normalize():
    assert normalize_text("Hello \u00a0  world\r\n\r\n\r\n\r\nnext\x00") == "Hello world\n\nnext"
    assert normalize_text("state-\nof-art") == "stateof-art"
    assert normalize_text("ﬁnance") == "finance"  # NFKC ligature


def test_header_footer_removal():
    segs = [Segment(f"ACME Confidential\nReal content number {i} is here.\nPage {i}", page=i) for i in range(1, 5)]
    cleaned, rep = clean_segments(segs)
    assert all("ACME" not in s.text and "Page" not in s.text for s in cleaned)
    assert rep["removed_header_footer_lines"] >= 8


def test_empty_segments_dropped():
    cleaned, rep = clean_segments([Segment("   \n  ", page=1), Segment("Real text here.", page=2)])
    assert len(cleaned) == 1 and rep["dropped_empty_segments"] == 1


def _long_text(n=60):
    return " ".join(f"Sentence number {i} talks about quarterly planning and budgets." for i in range(n))


def test_chunk_size_limit_and_ids():
    ch = Chunker(100, 20)
    chunks = ch.chunk_document("doc_x", [Segment(_long_text(), page=3)])
    assert len(chunks) > 3
    assert all(c.token_estimate <= 100 for c in chunks)
    assert [c.chunk_id for c in chunks] == [f"doc_x::{i:04d}" for i in range(len(chunks))]
    assert all(c.page_number == 3 for c in chunks)


def test_sentence_boundaries_preserved():
    chunks = Chunker(100, 0).chunk_document("d", [Segment(_long_text(), page=1)])
    assert all(c.text.rstrip().endswith(".") for c in chunks)


def test_overlap_present():
    chunks = Chunker(100, 30).chunk_document("d", [Segment(_long_text(), page=1)])
    tail = chunks[0].text.split(". ")[-1]
    assert tail.rstrip(".") in chunks[1].text


def test_no_overlap_when_zero():
    chunks = Chunker(100, 0).chunk_document("d", [Segment(_long_text(), page=1)])
    sents = [s for c in chunks for s in c.text.split(". ")]
    assert len(sents) == len(set(sents))


def test_oversized_sentence_hard_split():
    chunks = Chunker(50, 0).chunk_document("d", [Segment("word " * 400, page=1)])
    assert len(chunks) > 3 and all(c.token_estimate <= 50 for c in chunks)


def test_table_rows_stay_whole():
    rows = "\n".join(f"id: {i} | name: item{i} | value: {i * 7}" for i in range(40))
    chunks = Chunker(60, 0).chunk_document("t", [Segment(rows, section="rows 1-40", kind="table")])
    for c in chunks:
        assert all(l.startswith("id: ") for l in c.text.split("\n"))


def test_invalid_config():
    with pytest.raises(ValueError):
        Chunker(100, 100)
    with pytest.raises(ValueError):
        Chunker(100, 10, mode="semantic")


def test_semantic_mode_breaks_on_topic_shift():
    a = ["Cats purr and chase mice around the barn.", "Kittens nap on warm windowsills all day."] * 4
    b = ["Quarterly revenue exceeded the budget forecast.", "Finance approved the new capital expenditure plan."] * 4

    def embed(texts):
        out = np.zeros((len(texts), 2), dtype=np.float32)
        for i, t in enumerate(texts):
            out[i] = [1, 0] if any(w in t.lower() for w in ("cat", "kitten")) else [0, 1]
        return out

    text = " ".join(a + b)
    sem = Chunker(400, 0, "semantic", embed_fn=embed, threshold=0.5, min_tokens=20).chunk_document("s", [Segment(text)])
    rec = Chunker(400, 0).chunk_document("s", [Segment(text)])
    assert len(sem) == 2 and len(rec) == 1
    assert "Quarterly" not in sem[0].text and "Cats" not in sem[1].text


def test_dedupe_chunks():
    chunks = Chunker(60, 0).chunk_document("d", [Segment("Same sentence repeated here. " * 1, page=1),
                                                  Segment("Same sentence repeated here.", page=2)])
    unique, dups = dedupe_chunks(chunks)
    assert dups == 1 and unique[0].chunk_id == "d::0000"
    assert estimate_tokens("hello world") >= 2
