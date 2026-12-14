"""Boundary-aware chunking with overlap.

recursive: paragraph -> sentence (or table row) units packed greedily to a token budget.
semantic : same, but also breaks where adjacent-sentence embedding similarity drops
           (topic shift) once a minimum size is reached.
"""
import re
from dataclasses import dataclass
from typing import Callable

import numpy as np

from app.chunking.tokens import estimate_tokens, split_long, split_sentences
from app.ingestion.extractors.base import Segment


@dataclass
class Chunk:
    chunk_id: str
    document_id: str
    chunk_index: int
    text: str
    page_number: int | None
    section: str | None
    token_estimate: int


class Chunker:
    def __init__(self, size: int = 200, overlap: int = 40, mode: str = "recursive",
                 embed_fn: Callable[[list[str]], np.ndarray] | None = None,
                 threshold: float = 0.35, min_tokens: int = 60):
        if size < 20:
            raise ValueError("chunk size must be >= 20 tokens")
        if not 0 <= overlap < size:
            raise ValueError("overlap must be >= 0 and smaller than chunk size")
        if mode not in ("recursive", "semantic"):
            raise ValueError("mode must be 'recursive' or 'semantic'")
        if mode == "semantic" and embed_fn is None:
            raise ValueError("semantic mode requires embed_fn")
        self.size, self.overlap, self.mode = size, overlap, mode
        self.embed_fn, self.threshold, self.min_tokens = embed_fn, threshold, min_tokens

    # ---- units -----------------------------------------------------------
    def _units(self, seg: Segment) -> list[str]:
        units: list[str] = []
        for para in re.split(r"\n\s*\n", seg.text):
            parts = para.split("\n") if seg.kind == "table" else split_sentences(para)
            for p in parts:
                p = p.strip()
                if not p:
                    continue
                if estimate_tokens(p) > self.size:
                    units.extend(split_long(p, self.size))
                else:
                    units.append(p)
        return units

    def _semantic_breaks(self, units: list[str]) -> set[int]:
        if self.mode != "semantic" or len(units) < 4:
            return set()
        emb = np.asarray(self.embed_fn(units), dtype=np.float32)  # type: ignore[misc]
        breaks = set()
        for i in range(2, len(units) - 1):
            a, b = emb[max(0, i - 2):i].mean(0), emb[i:i + 2].mean(0)
            denom = float(np.linalg.norm(a) * np.linalg.norm(b)) or 1.0
            if float(a @ b) / denom < self.threshold:
                breaks.add(i)
        return breaks

    # ---- packing ---------------------------------------------------------
    def _pack(self, units: list[str], sep: str, breaks: set[int]) -> list[str]:
        toks = [estimate_tokens(u) for u in units]
        chunks: list[str] = []
        cur: list[int] = []
        cur_tok, fresh = 0, False

        def emit():
            chunks.append(sep.join(units[j] for j in cur))

        for i, t in enumerate(toks):
            topic_break = i in breaks and cur_tok >= self.min_tokens
            if cur and (cur_tok + t > self.size or topic_break):
                if fresh:
                    emit()
                keep: list[int] = []
                if not topic_break:
                    k = 0
                    for j in reversed(cur):
                        if k + toks[j] > self.overlap:
                            break
                        keep.insert(0, j)
                        k += toks[j]
                    while keep and sum(toks[j] for j in keep) + t > self.size:
                        keep.pop(0)
                cur, cur_tok, fresh = keep, sum(toks[j] for j in keep), False
            cur.append(i)
            cur_tok += t
            fresh = True
        if cur and fresh:
            emit()
        return chunks

    def chunk_document(self, document_id: str, segments: list[Segment]) -> list[Chunk]:
        out: list[Chunk] = []
        for seg in segments:  # chunks never cross segment (page/section) boundaries
            units = self._units(seg)
            if not units:
                continue
            sep = "\n" if seg.kind == "table" else " "
            for text in self._pack(units, sep, self._semantic_breaks(units)):
                idx = len(out)
                out.append(Chunk(f"{document_id}::{idx:04d}", document_id, idx, text,
                                 seg.page, seg.section, estimate_tokens(text)))
        return out
