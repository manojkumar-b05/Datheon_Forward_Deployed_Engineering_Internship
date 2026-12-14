import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile

from app.container import container
from app.core.exceptions import FileValidationError, ForbiddenError, NotFoundError
from app.core.security import get_clearance, require_clearance
from app.metadata.loader import parse_sidecar
from app.metadata.models import DocumentMetadata, date_to_int
from app.schemas.api import MetadataPatch, UploadResponse
from app.services import ingestion_service as svc

router = APIRouter(tags=["documents"])


def _visible_doc(document_id: str, clearance: int) -> dict:
    doc = container.db.documents.get(document_id)
    if not doc or doc["access_tier"] > clearance:  # same 404 for "missing" and "not allowed": no existence leak
        raise NotFoundError("Document not found")
    return doc


@router.post("/documents/upload", response_model=UploadResponse, status_code=202,
             summary="Upload one or many documents (PDF, CSV, Markdown) for batch ingestion")
def upload_documents(
    files: list[UploadFile] = File(...),
    department: str | None = Form(None),
    access_tier: int | None = Form(None),
    document_date: str | None = Form(None),
    metadata_file: UploadFile | None = File(None, description="Sidecar JSON/CSV: per-file department, access_tier, document_date"),
    clearance: int = Depends(require_clearance(3)),
):
    sidecar = parse_sidecar(metadata_file.filename or "metadata.json", metadata_file.file.read()) if metadata_file else {}
    form = {"department": department, "access_tier": access_tier, "document_date": document_date}
    outcomes, items = [], []
    for f in files:
        outcome, item = svc.register_upload(f.filename or "unnamed", f.file, form, sidecar, clearance)
        outcomes.append(outcome)
        if item:
            items.append(item)
    svc.submit(items)
    count = lambda st: sum(o.status == st for o in outcomes)
    return {"accepted": count("queued"), "duplicates": count("duplicate"), "rejected": count("rejected"),
            "results": [o.__dict__ for o in outcomes]}


@router.get("/documents", summary="List documents (filtered to your clearance)")
def list_documents(status: str | None = None, department: str | None = None, file_type: str | None = None,
                   q: str | None = Query(None, max_length=100), limit: int = Query(50, ge=1, le=200),
                   offset: int = Query(0, ge=0), clearance: int = Depends(get_clearance)):
    items, total = container.db.documents.list_docs(clearance, status, department, file_type, q, limit, offset)
    return {"total": total, "limit": limit, "offset": offset, "items": items}


@router.get("/documents/{document_id}", summary="Document details with a chunk preview")
def document_details(document_id: str, chunk_limit: int = Query(20, ge=0, le=200), clearance: int = Depends(get_clearance)):
    doc = _visible_doc(document_id, clearance)
    chunks = container.store.get_document_chunks(document_id, limit=chunk_limit) if chunk_limit else []
    return {**doc, "chunks": chunks}


@router.get("/ingestion/status/{document_id}", summary="Ingestion status of one document")
def ingestion_status(document_id: str, clearance: int = Depends(get_clearance)):
    d = _visible_doc(document_id, clearance)
    return {k: d[k] for k in ("document_id", "filename", "status", "error", "chunk_count", "total_seconds", "timings")}


@router.delete("/documents/{document_id}", status_code=204, summary="Delete a document and all its vectors (admin)")
def delete_document(document_id: str, clearance: int = Depends(require_clearance(4))):
    doc = _visible_doc(document_id, clearance)
    container.store.delete_document(document_id)
    container.db.documents.delete(document_id)
    if doc.get("source_path"):
        Path(doc["source_path"]).unlink(missing_ok=True)
    return Response(status_code=204)


@router.patch("/documents/{document_id}/metadata", summary="Update document metadata (SQLite + vectors)")
def patch_metadata(document_id: str, body: MetadataPatch, clearance: int = Depends(require_clearance(3))):
    doc = _visible_doc(document_id, clearance)
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise FileValidationError("No metadata fields supplied")
    if changes.get("access_tier", 0) > clearance:
        raise ForbiddenError(f"Cannot set tier above your clearance ({clearance})")
    merged = DocumentMetadata(department=changes.get("department", doc["department"]),
                              access_tier=changes.get("access_tier", doc["access_tier"]),
                              document_date=changes.get("document_date", doc["document_date"]))
    container.db.documents.update(document_id, department=merged.department, access_tier=merged.access_tier,
                                  document_date=merged.document_date.isoformat())
    n = container.store.update_document_metadata(document_id, {
        "department": merged.department, "access_tier": merged.access_tier,
        "document_date": merged.document_date.isoformat(), "date_int": date_to_int(merged.document_date)})
    return {"document_id": document_id, "vectors_updated": n, "department": merged.department,
            "access_tier": merged.access_tier, "document_date": merged.document_date.isoformat()}


@router.get("/metadata/summary", summary="Distinct metadata values for filter dropdowns")
def metadata_summary(clearance: int = Depends(get_clearance)):
    d = container.db.documents
    return {"departments": d.group_count("department", clearance), "file_types": d.group_count("file_type", clearance),
            "tiers": d.group_count("access_tier", clearance), "date_range": d.date_range(clearance),
            "your_clearance": clearance}
