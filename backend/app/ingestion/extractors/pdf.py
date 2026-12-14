import logging
from pathlib import Path

import pymupdf

from app.core.exceptions import ExtractionError
from app.ingestion.extractors.base import ExtractionResult, Segment

logger = logging.getLogger(__name__)


def extract_pdf(path: Path) -> ExtractionResult:
    """Page-by-page extraction (memory friendly)."""
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        raise ExtractionError(f"Corrupted or unreadable PDF: {exc}") from exc
    with doc:
        if doc.needs_pass:
            raise ExtractionError("PDF is password protected")
        pages = doc.page_count
        segments = []
        for i in range(pages):
            try:
                text = doc[i].get_text("text")
            except Exception as exc:  # one bad page must not kill the document
                logger.warning("%s: page %d unreadable (%s)", path.name, i + 1, exc)
                continue
            if text.strip():
                segments.append(Segment(text=text, page=i + 1))
    if not segments:
        raise ExtractionError("No extractable text (scanned/image-only PDF? OCR is not enabled)")
    return ExtractionResult(segments=segments, page_count=pages)
