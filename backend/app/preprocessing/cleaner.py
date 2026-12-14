import re
import unicodedata
from collections import Counter

from app.ingestion.extractors.base import Segment

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PAGE_NO = re.compile(r"^\s*(page\s*)?\d{1,4}(\s*(of|/)\s*\d{1,4})?\s*$", re.I)


def normalize_text(text: str, dehyphenate: bool = True) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\u00ad", "")
    text = _CONTROL.sub("", text)
    if dehyphenate:
        text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" *\n *", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def reflow(text: str) -> str:
    """Join hard-wrapped lines inside paragraphs (PDF/Markdown) into single lines."""
    paras = [re.sub(r"\s*\n\s*", " ", p).strip() for p in re.split(r"\n\s*\n", text)]
    return "\n\n".join(p for p in paras if p)


def _strip_page_artifacts(segments: list[Segment]) -> tuple[list[Segment], int]:
    paged = [s for s in segments if s.page is not None]
    if len(paged) < 3:
        repeated: set[str] = set()
    else:
        counts: Counter = Counter()
        for s in paged:
            counts.update({ln.strip() for ln in s.text.split("\n") if 0 < len(ln.strip()) <= 80})
        threshold = max(3, int(0.6 * len(paged)))
        repeated = {ln for ln, n in counts.items() if n >= threshold}
    removed = 0
    out = []
    for s in segments:
        if s.page is None:
            out.append(s)
            continue
        keep = []
        for ln in s.text.split("\n"):
            if ln.strip() in repeated or _PAGE_NO.match(ln):
                removed += 1
            else:
                keep.append(ln)
        out.append(Segment("\n".join(keep), s.page, s.section, s.kind))
    return out, removed


def clean_segments(segments: list[Segment]) -> tuple[list[Segment], dict]:
    segments, removed_lines = _strip_page_artifacts(segments)
    cleaned, dropped = [], 0
    for s in segments:
        text = normalize_text(s.text, dehyphenate=s.kind != "table")
        if s.kind != "table":
            text = reflow(text)
        if len(text) < 3:
            dropped += 1
            continue
        cleaned.append(Segment(text, s.page, s.section, s.kind))
    return cleaned, {"removed_header_footer_lines": removed_lines, "dropped_empty_segments": dropped}
