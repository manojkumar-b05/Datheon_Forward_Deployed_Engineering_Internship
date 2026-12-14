import statistics
from collections import deque
from time import perf_counter

from app.container import container
from app.core.security import resolve_max_tier
from app.vectorstore.filters import build_where


LATENCIES: deque = deque(maxlen=100)


def latency_stats() -> dict:
    if not LATENCIES:
        return {"last_ms": None, "avg_ms": None, "samples": 0}
    return {"last_ms": round(LATENCIES[-1], 1), "avg_ms": round(statistics.mean(LATENCIES), 1), "samples": len(LATENCIES)}


def semantic_search(query: str, top_k: int, clearance: int, requested_tier: int | None = None,
                    departments=None, date_from=None, date_to=None, file_types=None) -> dict:
    t0 = perf_counter()
    max_tier = resolve_max_tier(clearance, requested_tier)
    where = build_where(max_tier, departments, date_from, date_to, file_types)
    qvec = container.embedder.encode([query])[0]
    hits = container.store.query(qvec, top_k, where)
    LATENCIES.append((perf_counter() - t0) * 1000)
    results = []
    for h in hits:
        m = h["metadata"]
        if m["access_tier"] > clearance:  # defence in depth; should never trigger
            continue
        results.append({
            "chunk_id": h["chunk_id"], "text": h["text"], "similarity": round(h["similarity"], 4),
            "document_id": m["document_id"], "filename": m["filename"], "file_type": m["file_type"],
            "department": m["department"], "access_tier": m["access_tier"], "document_date": m["document_date"],
            "page_number": m["page_number"] if m["page_number"] >= 0 else None,
            "section": m.get("section") or None, "chunk_index": m["chunk_index"], "source": m["source"],
        })
    return {"query": query, "effective_max_tier": max_tier, "count": len(results), "results": results}
