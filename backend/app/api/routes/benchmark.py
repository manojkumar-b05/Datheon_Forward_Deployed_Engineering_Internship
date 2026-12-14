from fastapi import APIRouter, Depends

from app.benchmarking.report import aggregate
from app.benchmarking.runner import runner
from app.container import container
from app.core.exceptions import NotFoundError
from app.core.security import get_clearance, require_clearance
from app.schemas.api import BenchmarkRequest

router = APIRouter(tags=["benchmark"])


@router.post("/benchmark/run", status_code=202, summary="Start a real benchmark run (admin)")
def run_benchmark(body: BenchmarkRequest, _: int = Depends(require_clearance(4))):
    run_id = runner.start(body.batch_sizes, body.repeats)
    return {"run_id": run_id, "status": "running"}


@router.get("/benchmark/status")
def benchmark_status(_: int = Depends(get_clearance)):
    return runner.state


@router.get("/benchmark/results", summary="All benchmark runs (newest first)")
def list_results(_: int = Depends(get_clearance)):
    return container.db.benchmarks.list_runs()


@router.get("/benchmark/results/{run_id}", summary="Raw per-run records plus aggregates")
def get_result(run_id: str, _: int = Depends(get_clearance)):
    run = container.db.benchmarks.get_run(run_id)
    if not run:
        raise NotFoundError("Benchmark run not found")
    return {**run, "aggregates": aggregate(run["results"])}
