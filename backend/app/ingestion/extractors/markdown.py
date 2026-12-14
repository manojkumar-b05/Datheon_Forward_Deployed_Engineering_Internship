from pathlib import Path

import frontmatter
from markdown_it import MarkdownIt

from app.core.exceptions import ExtractionError
from app.ingestion.extractors.base import ExtractionResult, Segment, decode_bytes


def extract_markdown(path: Path) -> ExtractionResult:
    """Section-aware: one segment per heading section; the heading path prefixes the text."""
    raw = decode_bytes(path.read_bytes())
    try:
        body = frontmatter.loads(raw).content
    except Exception:
        body = raw
    tokens = MarkdownIt("commonmark").parse(body)
    stack: list[tuple[int, str]] = []
    buf: list[str] = []
    segments: list[Segment] = []

    def flush() -> None:
        text = "\n\n".join(b.strip() for b in buf if b.strip())
        buf.clear()
        if not text:
            return
        trail = " > ".join(t for _, t in stack)
        segments.append(Segment(text=f"{stack[-1][1]}\n\n{text}" if stack else text, section=trail or None))

    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t.type == "heading_open":
            flush()
            level = int(t.tag[1])
            title = tokens[i + 1].content.strip() if i + 1 < len(tokens) else ""
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            i += 3
            continue
        if t.type == "inline" or t.type in ("fence", "code_block"):
            buf.append(t.content)
        i += 1
    flush()
    if not segments:
        raise ExtractionError("Markdown file has no text content")
    return ExtractionResult(segments=segments)
