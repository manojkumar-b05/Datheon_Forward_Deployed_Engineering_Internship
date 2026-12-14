"""Validates benchmark MECHANICS with the test-only fake model. Timings from this test are not reportable."""
from app.benchmarking.corpus_generator import generate_corpus
from app.benchmarking.report import aggregate
from app.benchmarking.runner import BenchmarkRunner
from app.container import container


def test_corpus_unique_and_multi_format(tmp_path):
    items = generate_corpus(tmp_path, 12)
    assert {i.file_type for i in items} == {"markdown", "csv", "pdf"}
    assert len({i.path.read_bytes() for i in items}) == 12
    assert all(i.source == "synthetic-benchmark" for i in items)


def test_benchmark_run_records_real_measurements(client):
    runner = BenchmarkRunner()
    run_id = runner.start([3, 6], repeats=2, background=False)
    run = container.db.benchmarks.get_run(run_id)
    assert run["status"] == "completed" and len(run["results"]) == 4
    for r in run["results"]:
        assert r["failed"] == 0 and r["processed"] == r["documents"] == r["batch_size"]
        assert r["vectors_stored"] == r["chunks"] > 0
        stages = sum(r[k] for k in ("extraction_seconds", "cleaning_seconds", "chunking_seconds", "embedding_seconds", "insertion_seconds"))
        assert 0 < stages <= r["total_seconds"] * 1.05
        assert r["peak_memory_mb"] >= r["start_memory_mb"] > 0 and r["docs_per_second"] > 0
    agg = aggregate(run["results"])
    assert [a["batch_size"] for a in agg] == [3, 6] and agg[0]["runs"] == 2
    # benchmark collections are cleaned up and never pollute the production collection
    assert all(c.name == "vexora_chunks" or not c.name.startswith("bench_") for c in container.client.list_collections())
