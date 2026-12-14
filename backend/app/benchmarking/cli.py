"""Run the benchmark without the API:  python -m app.benchmarking.cli --sizes 10 50 100 200 --repeats 3"""
import argparse

from app.benchmarking.report import aggregate
from app.benchmarking.runner import DEFAULT_SIZES, runner
from app.container import container
from app.core.config import get_settings
from app.core.logging import setup_logging


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sizes", type=int, nargs="+", default=DEFAULT_SIZES)
    p.add_argument("--repeats", type=int, default=3)
    a = p.parse_args()
    setup_logging()
    run_id = runner.start(a.sizes, a.repeats, background=False)
    run = container.db.benchmarks.get_run(run_id)
    print(f"\nRun {run_id}: {run['status']}  (reports in {get_settings().benchmark_dir})")
    for row in aggregate(run["results"]):
        print(f"batch={row['batch_size']:>4}  total={row['total_seconds']['mean']}s  "
              f"docs/s={row['docs_per_second']['mean']}  peakMB={row['peak_memory_mb']['mean']}  failed={row['failed_documents']}")


if __name__ == "__main__":
    main()
