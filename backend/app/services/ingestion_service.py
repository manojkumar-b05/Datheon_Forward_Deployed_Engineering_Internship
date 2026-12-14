import logging
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path

from app.container import container
from app.core.config import get_settings
from app.core.exceptions import FileValidationError, VexoraError
from app.ingestion.detector import detect_file_type, sha256_file
from app.ingestion.pipeline import IngestItem, run_batch
from app.metadata.loader import resolve_metadata
from app.metadata.models import utc_now_iso

logger = logging.getLogger(__name__)


@dataclass
class UploadOutcome:
    filename: str
    status: str  # queued | duplicate | rejected
    document_id: str | None = None
    message: str = ""


def save_stream(stream, tmp_path: Path, max_bytes: int) -> None:
    written = 0
    with open(tmp_path, "wb") as out:
        for block in iter(lambda: stream.read(1 << 20), b""):
            written += len(block)
            if written > max_bytes:
                raise FileValidationError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
            out.write(block)


def register_upload(filename: str, stream, form_meta: dict, sidecar: dict, clearance: int
                    ) -> tuple[UploadOutcome, IngestItem | None]:
    s, db = get_settings(), container.db
    filename = Path(filename or "unnamed").name
    s.upload_dir.mkdir(parents=True, exist_ok=True)
    tmp = s.upload_dir / f".tmp-{uuid.uuid4().hex}"
    try:
        save_stream(stream, tmp, s.max_upload_mb * 1024 * 1024)
        file_type = detect_file_type(tmp, filename, s.max_upload_mb * 1024 * 1024)
        digest = sha256_file(tmp)
        doc_id = f"doc_{digest[:16]}"
        existing = db.documents.get(doc_id)
        if existing and existing["status"] in ("completed", "queued", "processing"):
            tmp.unlink(missing_ok=True)
            return UploadOutcome(filename, "duplicate", doc_id, f"Identical content already ingested as '{existing['filename']}'"), None
        meta, meta_source = resolve_metadata(filename, tmp, file_type, form_meta, sidecar)
        if meta.access_tier > clearance:
            raise FileValidationError(f"Cannot ingest at tier {meta.access_tier}: your clearance is {clearance}")
        final = s.upload_dir / f"{doc_id}{Path(filename).suffix.lower()}"
        shutil.move(str(tmp), final)
        db.documents.create({
            "document_id": doc_id, "sha256": digest, "filename": filename, "file_type": file_type,
            "department": meta.department, "access_tier": meta.access_tier,
            "document_date": meta.document_date.isoformat(), "ingestion_timestamp": utc_now_iso(),
            "status": "queued", "size_bytes": final.stat().st_size, "source_path": str(final),
            "metadata_source": meta_source, "chunk_count": 0,
        })
        item = IngestItem(final, filename, file_type, doc_id, meta, source=f"upload:{filename}")
        return UploadOutcome(filename, "queued", doc_id, "Queued for ingestion"), item
    except VexoraError as exc:
        tmp.unlink(missing_ok=True)
        return UploadOutcome(filename, "rejected", None, exc.detail), None
    except Exception as exc:  # never leak internals, never lose the temp file
        tmp.unlink(missing_ok=True)
        logger.exception("Unexpected upload failure for %s", filename)
        return UploadOutcome(filename, "rejected", None, f"Unexpected error: {type(exc).__name__}"), None


def _job(items: list[IngestItem]) -> None:
    s = get_settings()
    try:
        run_batch(items, container.store, container.embedder, container.make_chunker(), db=container.db,
                  memory_guard_mb=s.memory_guard_mb)
    except Exception as exc:
        logger.exception("Ingestion job crashed")
        for it in items:
            container.db.documents.update(it.document_id, status="failed", error=f"Job crashed: {exc}"[:500])


def submit(items: list[IngestItem]) -> None:
    if not items:
        return
    if get_settings().ingest_inline:
        _job(items)
    else:
        container.executor.submit(_job, items)
