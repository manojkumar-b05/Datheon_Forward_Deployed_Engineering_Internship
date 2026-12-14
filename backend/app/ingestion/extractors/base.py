from dataclasses import dataclass, field


@dataclass
class Segment:
    text: str
    page: int | None = None
    section: str | None = None
    kind: str = "text"  # "text" | "table"


@dataclass
class ExtractionResult:
    segments: list[Segment]
    page_count: int | None = None
    extra: dict = field(default_factory=dict)


def decode_bytes(raw: bytes) -> str:
    """Encoding handling: UTF-8 (with/without BOM), then UTF-16 with BOM, then cp1252, then latin-1."""
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16")
    for enc in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")
