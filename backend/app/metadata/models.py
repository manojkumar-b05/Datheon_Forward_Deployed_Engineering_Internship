import re
from datetime import date, datetime, timezone

from pydantic import BaseModel, Field, field_validator

_DEPT_RE = re.compile(r"^[a-z0-9][a-z0-9 _&-]{0,63}$")


class DocumentMetadata(BaseModel):
    department: str = "general"
    access_tier: int = Field(default=1, ge=1, le=4)
    document_date: date = Field(default_factory=date.today)

    @field_validator("department")
    @classmethod
    def _clean_department(cls, v: str) -> str:
        v = v.strip().lower()
        if not _DEPT_RE.match(v):
            raise ValueError("department must be 1-64 chars: letters, digits, space, _, & or -")
        return v


def date_to_int(d: date | str) -> int:
    if isinstance(d, str):
        d = date.fromisoformat(d)
    return d.year * 10000 + d.month * 100 + d.day


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def chunk_metadata(*, document_id: str, filename: str, file_type: str, meta: DocumentMetadata,
                   ingestion_ts: str, chunk, source: str, model: str, dim: int) -> dict:
    """Flat scalar-only metadata (ChromaDB requirement). No None values allowed."""
    return {
        "document_id": document_id,
        "filename": filename,
        "file_type": file_type,
        "department": meta.department,
        "access_tier": meta.access_tier,
        "document_date": meta.document_date.isoformat(),
        "date_int": date_to_int(meta.document_date),
        "ingestion_timestamp": ingestion_ts,
        "chunk_id": chunk.chunk_id,
        "chunk_index": chunk.chunk_index,
        "page_number": chunk.page_number if chunk.page_number is not None else -1,
        "section": chunk.section or "",
        "source": source,
        "embedding_model": model,
        "embedding_dim": dim,
    }
