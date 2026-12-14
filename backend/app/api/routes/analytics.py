from fastapi import APIRouter, Depends

from app.core.config import get_settings
from app.core.security import TIER_NAMES, get_clearance
from app.services.analytics_service import dashboard

router = APIRouter(tags=["analytics"])


@router.get("/analytics/dashboard", summary="Aggregated dashboard metrics")
def get_dashboard(clearance: int = Depends(get_clearance)):
    return dashboard(clearance)


@router.get("/system/config", summary="Read-only runtime configuration")
def system_config(clearance: int = Depends(get_clearance)):
    s = get_settings()
    return {"embedding_model": s.embedding_model, "embedding_batch_size": s.embedding_batch_size,
            "chunking_mode": s.chunking_mode, "chunk_size_tokens": s.chunk_size_tokens,
            "chunk_overlap_tokens": s.chunk_overlap_tokens, "chroma_insert_batch": s.chroma_insert_batch,
            "max_upload_mb": s.max_upload_mb, "memory_guard_mb": s.memory_guard_mb,
            "collection": s.collection_name, "distance_metric": "cosine",
            "tier_names": TIER_NAMES, "your_clearance": clearance}
