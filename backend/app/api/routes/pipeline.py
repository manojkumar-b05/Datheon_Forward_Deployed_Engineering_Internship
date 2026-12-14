from fastapi import APIRouter, Depends, Query

from app.core.security import get_clearance
from app.services import analytics_service as svc

router = APIRouter(tags=["pipeline"])


@router.get("/pipeline/graph", summary="Stage-by-stage pipeline graph with real metrics")
def graph(clearance: int = Depends(get_clearance)):
    return svc.pipeline_graph(clearance)


@router.get("/pipeline/embedding-map", summary="2-D PCA map of stored vectors (tier-filtered)")
def emb_map(limit: int = Query(400, ge=10, le=1000), clearance: int = Depends(get_clearance)):
    return svc.embedding_map(clearance, limit)


@router.get("/pipeline/chunk-preview", summary="One stored chunk with the head of its vector (tier-filtered)")
def preview(document_id: str | None = None, clearance: int = Depends(get_clearance)):
    return svc.chunk_preview(clearance, document_id) or {"chunk_id": None}
