from app.core.exceptions import ExtractionError
from app.ingestion.extractors.base import Segment

MIN_TOTAL_CHARS = 20


def validate_segments(segments: list[Segment]) -> None:
    if not segments or sum(len(s.text) for s in segments) < MIN_TOTAL_CHARS:
        raise ExtractionError("Document has no usable content after cleaning")
