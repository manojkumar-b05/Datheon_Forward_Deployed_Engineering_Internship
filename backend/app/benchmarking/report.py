import csv
import json
import statistics
from pathlib import Path

METRICS = ["total_seconds", "extraction_seconds", "cleaning_seconds", "chunking_seconds", "embedding_seconds",
           "insertion_seconds", "docs_per_second", "chunks_per_second", "peak_memory_mb", "memory_delta_mb"]


def aggregate(results: list[dict]) -> list[dict]:
    """Mean/stdev/min/max per batch size across repeats. Only real recorded values are used."""
    out = []
    for bs in sorted({r["batch_size"] for r in results}):
        rows = [r for r in results if r["batch_size"] == bs]
        entry = {"batch_size": bs, "runs": len(rows), "failed_documents": sum(r["failed"] for r in rows),
                 "chunks_per_run": round(statistics.mean(r["chunks"] for r in rows), 1)}
        for m in METRICS:
            vals = [r[m] for r in rows]
            entry[m] = {"mean": round(statistics.mean(vals), 4),
                        "stdev": round(statistics.stdev(vals), 4) if len(vals) > 1 else 0.0,
                        "min": round(min(vals), 4), "max": round(max(vals), 4)}
        out.append(entry)
    return out


def write_reports(out_dir: Path, run: dict) -> dict[str, str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    base = out_dir / run["run_id"]
    base.with_suffix(".json").write_text(json.dumps(run, indent=2), encoding="utf-8")
    with open(base.with_suffix(".csv"), "w", newline="", encoding="utf-8") as f:
        if run["results"]:
            w = csv.DictWriter(f, fieldnames=list(run["results"][0].keys()))
            w.writeheader()
            w.writerows(run["results"])
    cfg = run["config"]
    lines = [f"# Benchmark {run['run_id']}", "",
             f"- Embedding model: {cfg.get('embedding_model')} (embed batch {cfg.get('embed_batch_size')})",
             f"- Chunking: {cfg.get('chunking_mode')} size={cfg.get('chunk_size')} overlap={cfg.get('chunk_overlap')}",
             f"- Repeats per batch size: {cfg.get('repeats')}; model load (excluded from timings): {cfg.get('model_load_seconds')} s",
             "- Corpus: synthetic documents (md/csv/pdf mix); embedding cache disabled during runs", "",
             "| Batch | Runs | Total s (mean±sd) | Docs/s | Extract s | Chunk s | Embed s | Insert s | Peak MB | Failed |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for a in aggregate(run["results"]):
        lines.append(f"| {a['batch_size']} | {a['runs']} | {a['total_seconds']['mean']}±{a['total_seconds']['stdev']} | "
                     f"{a['docs_per_second']['mean']} | {a['extraction_seconds']['mean']} | {a['chunking_seconds']['mean']} | "
                     f"{a['embedding_seconds']['mean']} | {a['insertion_seconds']['mean']} | {a['peak_memory_mb']['mean']} | {a['failed_documents']} |")
    base.with_suffix(".md").write_text("\n".join(lines), encoding="utf-8")
    return {ext: str(base.with_suffix(f".{ext}")) for ext in ("json", "csv", "md")}
