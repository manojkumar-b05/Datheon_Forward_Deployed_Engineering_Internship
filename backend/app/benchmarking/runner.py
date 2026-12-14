"""Benchmark engine. Every number is measured from a real execution of the real pipeline."""
import gc
import logging
import shutil
import threading
import uuid
from time import perf_counter

from app.benchmarking.corpus_generator import generate_corpus
from app.benchmarking.report import aggregate, write_reports
from app.benchmarking.timers import MemorySampler, rss_mb
from app.container import container
from app.core.config import get_settings
from app.core.exceptions import ConflictError
from app.ingestion.pipeline import run_batch
from app.metadata.models import utc_now_iso
from app.vectorstore.chroma_store import ChromaStore

logger = logging.getLogger(__name__)
DEFAULT_SIZES = [10, 50, 100, 200]


class BenchmarkRunner:
    def __init__(self):
        self._lock = threading.Lock()
        self.state = {"running": False, "run_id": None, "message": "idle", "completed_steps": 0, "total_steps": 0}

    def start(self, batch_sizes: list[int], repeats: int, background: bool = True) -> str:
        with self._lock:
            if self.state["running"]:
                raise ConflictError("A benchmark is already running")
            run_id = f"bench_{utc_now_iso().replace(':', '').replace('-', '')[:15]}_{uuid.uuid4().hex[:4]}"
            self.state = {"running": True, "run_id": run_id, "message": "starting", "completed_steps": 0,
                          "total_steps": len(batch_sizes) * repeats}
        if background:
            threading.Thread(target=self._run, args=(run_id, batch_sizes, repeats), daemon=True).start()
        else:
            self._run(run_id, batch_sizes, repeats)
        return run_id

    def _set(self, **kw):
        self.state.update(kw)

    def _run(self, run_id: str, batch_sizes: list[int], repeats: int) -> None:
        s, db, emb = get_settings(), container.db, container.embedder
        config = {"batch_sizes": batch_sizes, "repeats": repeats, "embedding_model": emb.model_name,
                  "embed_batch_size": s.embedding_batch_size, "chunking_mode": s.chunking_mode,
                  "chunk_size": s.chunk_size_tokens, "chunk_overlap": s.chunk_overlap_tokens,
                  "memory_guard_mb": s.memory_guard_mb, "synthetic_corpus": True, "cache_disabled": True}
        db.benchmarks.create_run(run_id, utc_now_iso(), config)
        try:
            self._set(message="loading embedding model (excluded from timings)")
            t0 = perf_counter()
            emb.encode(["warm-up"], use_cache=False)  # model load + first-call overhead
            config["model_load_seconds"] = round(perf_counter() - t0, 3)
            chunker = container.make_chunker()
            results = []
            for bs in batch_sizes:
                corpus_dir = s.data_dir / "benchmark_corpus"
                self._set(message=f"generating synthetic corpus ({bs} docs)")
                items = generate_corpus(corpus_dir, bs)  # not timed
                for rep in range(1, repeats + 1):
                    self._set(message=f"batch {bs}, repeat {rep}/{repeats}")
                    gc.collect()
                    store = ChromaStore(container.client, f"bench_{run_id[-8:]}_{bs}_{rep}", s.chroma_insert_batch)
                    try:
                        with MemorySampler() as mem:
                            t0 = perf_counter()
                            res = run_batch(items, store, emb, chunker, db=None, use_cache=False,
                                            memory_guard_mb=s.memory_guard_mb)
                            wall = perf_counter() - t0
                        stored = store.count()
                    finally:
                        store.drop()
                    t = res.timings
                    metrics = {
                        "documents": len(items), "processed": res.documents, "failed": res.failed, "chunks": res.chunks,
                        "vectors_stored": stored, "total_seconds": round(wall, 4),
                        "extraction_seconds": t.get("extraction", 0), "cleaning_seconds": t.get("cleaning", 0),
                        "chunking_seconds": t.get("chunking", 0), "embedding_seconds": t.get("embedding", 0),
                        "insertion_seconds": t.get("insertion", 0),
                        "docs_per_second": round(res.documents / wall, 4) if wall else 0.0,
                        "chunks_per_second": round(res.chunks / wall, 4) if wall else 0.0,
                        "start_memory_mb": round(mem.start_mb, 1), "peak_memory_mb": round(mem.peak_mb, 1),
                        "memory_delta_mb": round(mem.peak_mb - mem.start_mb, 1),
                    }
                    db.benchmarks.add_result(run_id, bs, rep, metrics)
                    results.append({"batch_size": bs, "repeat": rep, **metrics})
                    self.state["completed_steps"] += 1
                    gc.collect()
            db.benchmarks.finish_run(run_id, "completed")
            run = db.benchmarks.get_run(run_id)
            run["config"] = config
            write_reports(s.benchmark_dir, run)
            self._set(running=False, message="completed")
        except Exception as exc:
            logger.exception("Benchmark failed")
            db.benchmarks.finish_run(run_id, "failed", str(exc)[:500])
            self._set(running=False, message=f"failed: {exc}")
        finally:
            shutil.rmtree(get_settings().data_dir / "benchmark_corpus_tmp", ignore_errors=True)
            self.state["running"] = False


runner = BenchmarkRunner()
