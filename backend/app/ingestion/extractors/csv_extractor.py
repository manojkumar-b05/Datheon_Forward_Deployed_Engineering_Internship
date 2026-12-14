import io
from pathlib import Path

import pandas as pd

from app.core.exceptions import ExtractionError
from app.ingestion.extractors.base import ExtractionResult, Segment, decode_bytes


def extract_csv(path: Path, rows_per_segment: int = 10) -> ExtractionResult:
    """Each row becomes 'column: value | column: value'; rows are grouped into segments."""
    text = decode_bytes(path.read_bytes())
    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False, sep=None, engine="python")
    except pd.errors.EmptyDataError as exc:
        raise ExtractionError("CSV contains no data") from exc
    except (pd.errors.ParserError, ValueError) as exc:
        raise ExtractionError(f"Malformed CSV: {exc}") from exc
    df.columns = [str(c).strip() for c in df.columns]
    records = df.to_dict("records")
    lines = []
    for rec in records:
        line = " | ".join(f"{k}: {str(v).strip()}" for k, v in rec.items() if str(v).strip())
        if line:
            lines.append(line)
    if not lines:
        raise ExtractionError("CSV has headers but no non-empty rows")
    segments = []
    for start in range(0, len(lines), rows_per_segment):
        group = lines[start:start + rows_per_segment]
        segments.append(Segment(text="\n".join(group), section=f"rows {start + 1}-{start + len(group)}", kind="table"))
    return ExtractionResult(segments=segments, extra={"columns": list(df.columns), "rows": len(lines)})
