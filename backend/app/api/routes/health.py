import platform
import time

import psutil
from fastapi import APIRouter

from app.container import container
from app.core.config import get_settings

router = APIRouter(tags=["health"])
_started = time.time()


@router.get("/health")
def health() -> dict:
    s = get_settings()
    vm = psutil.virtual_memory()
    try:
        vectors, store_ok = container.store.count(), True
    except Exception:
        vectors, store_ok = None, False
    return {
        "status": "ok" if store_ok else "degraded", "app": s.app_name, "version": s.version,
        "python": platform.python_version(), "uptime_seconds": round(time.time() - _started, 1),
        "process_memory_mb": round(psutil.Process().memory_info().rss / 1024 ** 2, 1),
        "system_memory_total_gb": round(vm.total / 1024 ** 3, 1),
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "system_memory_percent": vm.percent,
        "system_memory_available_gb": round(vm.available / 1024 ** 3, 1),
        "vector_store": {"ok": store_ok, "vectors": vectors},
        "embedding_model": container.embedder.model_name, "model_loaded": container.embedder.loaded,
    }
