"""Metadata resolution. Precedence: upload form > sidecar file > Markdown front matter > defaults."""
import csv
import io
import json
import logging
from pathlib import Path

from pydantic import ValidationError

from app.core.exceptions import FileValidationError
from app.metadata.models import DocumentMetadata

logger = logging.getLogger(__name__)
FIELDS = ("department", "access_tier", "document_date")


def parse_sidecar(filename: str, data: bytes) -> dict[str, dict]:
    """Sidecar formats: JSON {"file.pdf": {...}, "*": {...defaults}} / JSON list / CSV with a filename column."""
    text = data.decode("utf-8-sig", errors="replace")
    try:
        if filename.lower().endswith(".csv"):
            rows = list(csv.DictReader(io.StringIO(text)))
        else:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return {k: {f: v[f] for f in FIELDS if f in v} for k, v in obj.items() if isinstance(v, dict)}
            rows = obj
        out = {}
        for r in rows:
            name = r.get("filename")
            if name:
                out[name] = {f: r[f] for f in FIELDS if r.get(f) not in (None, "")}
        return out
    except (json.JSONDecodeError, AttributeError, TypeError, csv.Error) as exc:
        raise FileValidationError(f"Invalid metadata file: {exc}") from exc


def read_frontmatter(path: Path) -> dict:
    try:
        import frontmatter

        post = frontmatter.loads(path.read_text(encoding="utf-8-sig", errors="replace"))
        return {f: post.metadata[f] for f in FIELDS if f in post.metadata}
    except Exception:  # malformed YAML is not fatal
        logger.debug("No usable front matter in %s", path)
        return {}


def resolve_metadata(filename: str, path: Path, file_type: str, form: dict, sidecar: dict[str, dict]
                     ) -> tuple[DocumentMetadata, str]:
    layers = [
        ("form", {k: v for k, v in form.items() if v not in (None, "")}),
        ("sidecar", {**sidecar.get("*", {}), **sidecar.get(filename, {})}),
        ("frontmatter", read_frontmatter(path) if file_type == "markdown" else {}),
    ]
    merged, used = {}, []
    for name, values in layers:
        for field in FIELDS:
            if field in values and field not in merged:
                merged[field] = values[field]
                if name not in used:
                    used.append(name)
    try:
        meta = DocumentMetadata(**merged)
    except ValidationError as exc:
        msg = "; ".join(f"{e['loc'][0]}: {e['msg']}" for e in exc.errors())
        raise FileValidationError(f"Invalid metadata - {msg}") from exc
    return meta, "+".join(used) or "defaults"
