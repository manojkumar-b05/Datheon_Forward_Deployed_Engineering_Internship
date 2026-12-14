import os
from pathlib import Path

from app.container import container
from app.core.config import get_settings


def _dir_mb(path: Path) -> float:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return round(total / 1024 ** 2, 2)


def dashboard(clearance: int) -> dict:
    db, s = container.db, get_settings()
    summ = db.documents.summary(clearance)
    seconds = summ["seconds"] or 0
    recent, _ = db.documents.list_docs(clearance, limit=10)
    runs = db.benchmarks.list_runs()
    latest = next((r for r in runs if r["status"] == "completed"), None)
    emb = container.embedder
    return {
        "totals": {
            "documents": summ["total"], "completed": summ["completed"], "failed": summ["failed"],
            "in_progress": summ["active"], "chunks": summ["chunks"], "embeddings_stored": summ["chunks"],
            "processing_seconds": round(seconds, 3),
            "avg_docs_per_second": round(summ["completed"] / seconds, 3) if seconds else 0.0,
        },
        "by_department": db.documents.group_count("department", clearance),
        "by_file_type": db.documents.group_count("file_type", clearance),
        "by_tier": db.documents.group_count("access_tier", clearance),
        "by_status": db.documents.group_count("status", clearance),
        "ingestion_timeline": db.documents.per_day(clearance),
        "recent_activity": [{k: d[k] for k in ("document_id", "filename", "file_type", "department", "access_tier",
                                               "status", "chunk_count", "total_seconds", "ingestion_timestamp", "error")}
                            for d in recent],
        "vector_db": {**container.store.stats(), "disk_mb": _dir_mb(s.chroma_dir),
                      "embedding_model": emb.model_name, "embedding_dim": emb.dim, "model_loaded": emb.loaded,
                      "cached_embeddings": db.cache.count()},
        "latest_benchmark": {"run_id": latest["run_id"], "created_at": latest["created_at"]} if latest else None,
    }


# ---------------------------------------------------------------- pipeline studio
def _fmt_s(v: float) -> str:
    return f"{v:.2f} s" if v >= 0.01 else f"{v * 1000:.1f} ms"


def pipeline_graph(clearance: int) -> dict:
    import psutil

    from app.services.search_service import latency_stats

    db, s, emb = container.db, get_settings(), container.embedder
    docs, _ = db.documents.list_docs(clearance, status="completed", limit=100000)
    summ = db.documents.summary(clearance)
    stage = {k: 0.0 for k in ("extraction", "cleaning", "chunking", "embedding", "insertion")}
    for d in docs:
        for k in stage:
            stage[k] += (d.get("timings") or {}).get(k, 0.0)
    n, chunks = summ["completed"], summ["chunks"]
    size_mb = sum(d.get("size_bytes") or 0 for d in docs) / 1024 ** 2
    active, failed = summ["active"], summ["failed"]

    def rate(count, secs):
        return f"{count / secs:.1f}/s" if secs > 0 else "-"

    def status(done: bool, warn: bool = False) -> str:
        return "active" if active else ("warn" if warn else ("ok" if done else "idle"))

    nodes = [
        {"id": "upload", "label": "Upload", "subtitle": "PDF · CSV · Markdown", "status": status(summ["total"] > 0),
         "metrics": [{"label": "Documents", "value": str(summ["total"])}, {"label": "In progress", "value": str(active)},
                     {"label": "Stored size", "value": f"{size_mb:.2f} MB"}]},
        {"id": "extract", "label": "Extract", "subtitle": "PyMuPDF · Pandas · Markdown", "status": status(n > 0, failed > 0),
         "metrics": [{"label": "Completed", "value": str(n)}, {"label": "Failed", "value": str(failed)},
                     {"label": "Time", "value": _fmt_s(stage["extraction"])}, {"label": "Throughput", "value": rate(n, stage["extraction"])}]},
        {"id": "clean", "label": "Clean", "subtitle": "Normalize · dedupe", "status": status(n > 0),
         "metrics": [{"label": "Documents", "value": str(n)}, {"label": "Time", "value": _fmt_s(stage["cleaning"])},
                     {"label": "Throughput", "value": rate(n, stage["cleaning"])}]},
        {"id": "chunk", "label": "Chunk", "subtitle": f"{s.chunking_mode} · {s.chunk_size_tokens} tok · {s.chunk_overlap_tokens} overlap",
         "status": status(chunks > 0),
         "metrics": [{"label": "Chunks", "value": str(chunks)}, {"label": "Avg per doc", "value": f"{chunks / n:.1f}" if n else "-"},
                     {"label": "Time", "value": _fmt_s(stage["chunking"])}, {"label": "Throughput", "value": rate(chunks, stage["chunking"])}]},
        {"id": "embed", "label": "Embed", "subtitle": f"{emb.model_name.split('/')[-1]} · {emb.dim}-d", "status": status(chunks > 0),
         "metrics": [{"label": "Chunks embedded", "value": str(chunks)}, {"label": "Time", "value": _fmt_s(stage["embedding"])},
                     {"label": "Throughput", "value": rate(chunks, stage["embedding"])},
                     {"label": "Cache hits (session)", "value": str(getattr(emb, "stats", {}).get("cache_hits", 0))}]},
        {"id": "store", "label": "ChromaDB", "subtitle": "Cosine · HNSW", "status": status(chunks > 0),
         "metrics": [{"label": "Vectors", "value": str(container.store.count())}, {"label": "Insert time", "value": _fmt_s(stage["insertion"])},
                     {"label": "Throughput", "value": rate(chunks, stage["insertion"])}, {"label": "Disk", "value": f"{_dir_mb(s.chroma_dir)} MB"}]},
    ]
    ids = [x["id"] for x in nodes]
    vm = psutil.virtual_memory()
    return {"nodes": nodes, "edges": [{"source": a, "target": b} for a, b in zip(ids, ids[1:])],
            "search": latency_stats(),
            "system": {"cpu_percent": psutil.cpu_percent(interval=0.1), "ram_percent": vm.percent,
                       "ram_used_gb": round(vm.used / 1024 ** 3, 1), "ram_total_gb": round(vm.total / 1024 ** 3, 1),
                       "process_mb": round(psutil.Process().memory_info().rss / 1024 ** 2, 1)}}


def embedding_map(clearance: int, limit: int = 400) -> dict:
    import numpy as np

    res = container.store.collection.get(where={"access_tier": {"$lte": clearance}},
                                         include=["embeddings", "metadatas"], limit=limit)
    n = len(res["ids"])
    if n < 3:
        return {"count": n, "points": [], "similarity": None, "explained_variance": None}
    X = np.asarray(res["embeddings"], dtype=np.float32)
    Xc = X - X.mean(0)
    _, sv, vt = np.linalg.svd(Xc, full_matrices=False)
    xy = Xc @ vt[:2].T
    xy = xy / (np.abs(xy).max(0) + 1e-9)
    metas = res["metadatas"]
    points = [{"x": round(float(xy[i, 0]), 4), "y": round(float(xy[i, 1]), 4), "department": metas[i]["department"],
               "filename": metas[i]["filename"], "access_tier": metas[i]["access_tier"], "chunk_id": res["ids"][i]}
              for i in range(n)]
    idx = np.linspace(0, n - 1, min(10, n)).astype(int)
    Xs = X[idx] / (np.linalg.norm(X[idx], axis=1, keepdims=True) + 1e-9)
    sim = (Xs @ Xs.T)
    var = (sv[:2] ** 2) / (sv ** 2).sum()
    return {"count": n, "points": points,
            "similarity": {"labels": [f"{metas[i]['filename'][:14]}·{metas[i]['chunk_index']}" for i in idx],
                           "matrix": [[round(float(v), 3) for v in row] for row in sim]},
            "explained_variance": [round(float(v), 3) for v in var]}


def chunk_preview(clearance: int, document_id: str | None = None) -> dict | None:
    from app.vectorstore.filters import build_where

    res = container.store.collection.get(where=build_where(clearance, document_id=document_id), limit=1,
                                         include=["documents", "metadatas", "embeddings"])
    if not res["ids"]:
        return None
    vec = [round(float(v), 4) for v in res["embeddings"][0][:12]]
    return {"chunk_id": res["ids"][0], "text": res["documents"][0][:700], "metadata": res["metadatas"][0],
            "dimensions": len(res["embeddings"][0]), "vector_head": vec}
