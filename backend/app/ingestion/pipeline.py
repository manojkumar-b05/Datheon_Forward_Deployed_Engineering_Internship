"""Stage-wise batch ETL: extract -> clean -> chunk (per document), then embed and insert for the whole batch."""
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from time import perf_counter

from app.benchmarking.timers import rss_mb
from app.core.exceptions import ExtractionError, MemoryGuardError
from app.ingestion.extractors import extract
from app.metadata.models import DocumentMetadata, chunk_metadata, utc_now_iso
from app.preprocessing.cleaner import clean_segments
from app.preprocessing.dedupe import dedupe_chunks
from app.preprocessing.validator import validate_segments

logger = logging.getLogger(__name__)


@dataclass
class IngestItem:
    path: Path
    filename: str
    file_type: str
    document_id: str
    meta: DocumentMetadata
    source: str = "upload"


@dataclass
class BatchResult:
    documents: int = 0
    failed: int = 0
    chunks: int = 0
    timings: dict = field(default_factory=dict)
    errors: dict = field(default_factory=dict)


def _fail(db, item: IngestItem, exc: Exception, result: BatchResult) -> None:
    result.failed += 1
    result.errors[item.document_id] = str(exc)
    logger.warning("Ingestion failed for %s: %s", item.filename, exc)
    if db:
        db.documents.update(item.document_id, status="failed", error=str(exc)[:500])


def run_batch(items: list[IngestItem], store, embedder, chunker, db=None, use_cache: bool = True,
              embed_batch_size: int | None = None, memory_guard_mb: int | None = None) -> BatchResult:
    result = BatchResult()
    t = defaultdict(float)
    wall0 = perf_counter()
    ingestion_ts = utc_now_iso()
    prepared = []  # (item, chunks, pages, own_seconds)

    def guard():
        if memory_guard_mb and rss_mb() > memory_guard_mb:
            raise MemoryGuardError(f"Memory guard tripped: RSS {rss_mb():.0f} MB > {memory_guard_mb} MB")

    for item in items:
        try:
            guard()
            if db:
                db.documents.update(item.document_id, status="processing")
            t0 = perf_counter()
            ext = extract(item.path, item.file_type)
            t1 = perf_counter()
            segs, report = clean_segments(ext.segments)
            validate_segments(segs)
            t2 = perf_counter()
            chunks = chunker.chunk_document(item.document_id, segs)
            chunks, dups = dedupe_chunks(chunks)
            if not chunks:
                raise ExtractionError("No chunks could be produced from this document")
            t3 = perf_counter()
            t["extraction"] += t1 - t0
            t["cleaning"] += t2 - t1
            t["chunking"] += t3 - t2
            prepared.append((item, chunks, ext.page_count, t3 - t0, {"extraction": t1 - t0, "cleaning": t2 - t1, "chunking": t3 - t2}))
        except MemoryGuardError:
            raise
        except Exception as exc:  # isolate per-document failures
            _fail(db, item, exc, result)

    if prepared:
        texts = [c.text for _, chunks, _, _, _ in prepared for c in chunks]
        try:
            guard()
            t0 = perf_counter()
            vecs = embedder.encode(texts, use_cache=use_cache, batch_size=embed_batch_size)
            t["embedding"] = perf_counter() - t0

            ids, metas, k = [], [], 0
            for item, chunks, _, _, _ in prepared:
                for c in chunks:
                    ids.append(c.chunk_id)
                    metas.append(chunk_metadata(document_id=item.document_id, filename=item.filename,
                                                file_type=item.file_type, meta=item.meta, ingestion_ts=ingestion_ts,
                                                chunk=c, source=item.source, model=embedder.model_name, dim=embedder.dim))
            t0 = perf_counter()
            store.upsert(ids, vecs, texts, metas)
            t["insertion"] = perf_counter() - t0
        except MemoryGuardError:
            raise
        except Exception as exc:
            for item, *_rest in prepared:
                _fail(db, item, exc, result)
            prepared = []

    n_chunks_total = sum(len(c) for _, c, _, _, _ in prepared) or 1
    for item, chunks, pages, own, stages in prepared:
        share = len(chunks) / n_chunks_total
        doc_total = own + share * (t["embedding"] + t["insertion"])
        result.documents += 1
        result.chunks += len(chunks)
        if db:
            db.documents.update(
                item.document_id, status="completed", error=None, chunk_count=len(chunks), page_count=pages,
                total_seconds=round(doc_total, 4), embedding_model=embedder.model_name, embedding_dim=embedder.dim,
                ingestion_timestamp=ingestion_ts,
                timings_json=json.dumps({"processing_seconds": round(own, 4), **{k: round(v, 5) for k, v in stages.items()},
                                         "embedding": round(share * t["embedding"], 5),
                                         "insertion": round(share * t["insertion"], 5)}),
            )
    t["total"] = perf_counter() - wall0
    result.timings = {k: round(v, 6) for k, v in t.items()}
    return result
