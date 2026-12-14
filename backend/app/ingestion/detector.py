import hashlib
from pathlib import Path

from app.core.exceptions import FileValidationError

SUPPORTED = {".pdf": "pdf", ".csv": "csv", ".md": "markdown", ".markdown": "markdown"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def detect_file_type(path: Path, filename: str, max_bytes: int) -> str:
    """Validate by extension AND content (magic bytes), not extension alone."""
    ext = Path(filename).suffix.lower()
    if ext not in SUPPORTED:
        raise FileValidationError(f"Unsupported file type '{ext or 'none'}'. Allowed: .pdf, .csv, .md")
    size = path.stat().st_size
    if size == 0:
        raise FileValidationError("File is empty")
    if size > max_bytes:
        raise FileValidationError(f"File exceeds the {max_bytes // (1024 * 1024)} MB limit")
    with open(path, "rb") as f:
        head = f.read(2048)
    is_pdf = b"%PDF-" in head[:1024]
    ftype = SUPPORTED[ext]
    if ftype == "pdf" and not is_pdf:
        raise FileValidationError("Extension is .pdf but content is not a PDF")
    if ftype != "pdf":
        if is_pdf:
            raise FileValidationError("Content is a PDF but extension indicates a text format")
        if b"\x00" in head:
            raise FileValidationError("File contains binary data and cannot be read as text")
    return ftype
