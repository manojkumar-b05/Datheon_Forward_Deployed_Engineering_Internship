from fastapi import APIRouter, Depends

from app.core.security import get_clearance
from app.schemas.api import SearchRequest, SearchResponse
from app.services.search_service import semantic_search

router = APIRouter(tags=["search"])


@router.post("/search", response_model=SearchResponse,
             summary="Semantic search with metadata filters (access tier enforced server-side)")
def search(body: SearchRequest, clearance: int = Depends(get_clearance)):
    return semantic_search(body.query, body.top_k, clearance, body.max_tier, body.departments,
                           body.date_from, body.date_to, body.file_types)
