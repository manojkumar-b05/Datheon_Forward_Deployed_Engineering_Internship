"""Synthetic corpus for benchmarking. Documents are clearly labelled synthetic (source='synthetic-benchmark').
Content is deterministic per (index, seed) and unique per document, so SHA-256 dedupe never skips any."""
import hashlib
import random
from datetime import date, timedelta
from pathlib import Path

import pymupdf

from app.ingestion.pipeline import IngestItem
from app.metadata.models import DocumentMetadata

DEPARTMENTS = ["finance", "hr", "engineering", "legal", "sales", "operations"]
TOPICS = {
    "finance": ["quarterly revenue", "budget variance", "invoice reconciliation", "cash flow forecast", "audit findings"],
    "hr": ["employee onboarding", "leave policy", "performance review", "benefits enrollment", "training programme"],
    "engineering": ["deployment pipeline", "incident postmortem", "API latency", "database migration", "code review practice"],
    "legal": ["contract renewal", "data protection clause", "vendor agreement", "compliance review", "intellectual property"],
    "sales": ["pipeline coverage", "regional targets", "customer churn", "pricing proposal", "renewal forecast"],
    "operations": ["supply chain", "warehouse capacity", "service level", "maintenance schedule", "logistics planning"],
}
SENTENCES = [
    "The {t} review for this period highlights several changes that require attention from the team.",
    "Stakeholders agreed that {t} should be tracked weekly with clear ownership and documented decisions.",
    "A detailed analysis of {t} showed a measurable shift compared with the previous reporting cycle.",
    "Risks related to {t} were logged, and mitigation steps were assigned with target completion dates.",
    "Management requested additional data on {t} before approving the next phase of the plan.",
    "The working group recommends updating the {t} procedure to reflect lessons learned this quarter.",
    "Figures for {t} were validated against the source systems and reconciled with the finance ledger.",
    "Several open questions about {t} remain and will be addressed in the follow-up meeting next month.",
]


def _paragraphs(rng: random.Random, dept: str, idx: int, n_par: int) -> list[str]:
    out = []
    for p in range(n_par):
        topic = rng.choice(TOPICS[dept])
        sents = [rng.choice(SENTENCES).format(t=topic) for _ in range(rng.randint(4, 7))]
        sents.append(f"Reference code {dept.upper()}-{idx:05d}-{p} identifies this section.")
        out.append(" ".join(sents))
    return out


def _write_md(path: Path, dept: str, idx: int, rng: random.Random) -> None:
    lines = [f"# {dept.title()} Report {idx}", ""]
    for s in range(rng.randint(2, 4)):
        lines += [f"## Section {s + 1}: {rng.choice(TOPICS[dept]).title()}", ""]
        lines += [p + "\n" for p in _paragraphs(rng, dept, idx, rng.randint(1, 3))]
    path.write_text("\n".join(lines), encoding="utf-8")


def _write_csv(path: Path, dept: str, idx: int, rng: random.Random) -> None:
    rows = ["record_id,category,owner,amount,notes"]
    for r in range(rng.randint(15, 40)):
        topic = rng.choice(TOPICS[dept])
        rows.append(f"{idx}-{r},{topic},user{rng.randint(1, 30)},{rng.randint(100, 99999)},"
                    f"\"{rng.choice(SENTENCES).format(t=topic)}\"")
    path.write_text("\n".join(rows), encoding="utf-8")


def _write_pdf(path: Path, dept: str, idx: int, rng: random.Random) -> None:
    doc = pymupdf.open()
    for pg in range(rng.randint(2, 4)):
        page = doc.new_page()
        text = f"{dept.title()} Document {idx} - page {pg + 1}\n\n" + "\n\n".join(_paragraphs(rng, dept, idx * 10 + pg, 3))
        page.insert_textbox(pymupdf.Rect(50, 50, 545, 790), text, fontsize=10)
    doc.save(str(path))
    doc.close()


def generate_corpus(out_dir: Path, n: int, seed: int = 42) -> list[IngestItem]:
    out_dir.mkdir(parents=True, exist_ok=True)
    items = []
    for i in range(n):
        rng = random.Random(f"{seed}-{i}")
        dept = DEPARTMENTS[i % len(DEPARTMENTS)]
        kind = ("markdown", "csv", "pdf", "markdown")[i % 4]
        ext = {"markdown": "md", "csv": "csv", "pdf": "pdf"}[kind]
        path = out_dir / f"synthetic_{i:04d}.{ext}"
        if not path.exists():
            {"markdown": _write_md, "csv": _write_csv, "pdf": _write_pdf}[kind](path, dept, i, rng)
        meta = DocumentMetadata(department=dept, access_tier=rng.randint(1, 4),
                                document_date=date(2024, 1, 1) + timedelta(days=rng.randint(0, 700)))
        doc_id = "bench_" + hashlib.sha1(f"{seed}-{i}".encode()).hexdigest()[:12]
        items.append(IngestItem(path, path.name, kind, doc_id, meta, source="synthetic-benchmark"))
    return items
