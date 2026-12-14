from pathlib import Path

from app.core.config import get_settings
from app.core.exceptions import FileValidationError
from app.ingestion.extractors.base import ExtractionResult, Segment
from app.ingestion.extractors.csv_extractor import extract_csv
from app.ingestion.extractors.markdown import extract_markdown
from app.ingestion.extractors.pdf import extract_pdf


def extract(path: Path, file_type: str) -> ExtractionResult:
    if file_type == "pdf":
        return extract_pdf(path)
    if file_type == "csv":
        return extract_csv(path, get_settings().csv_rows_per_segment)
    if file_type == "markdown":
        return extract_markdown(path)
    raise FileValidationError(f"No extractor for file type '{file_type}'")


__all__ = ["extract", "ExtractionResult", "Segment"]
