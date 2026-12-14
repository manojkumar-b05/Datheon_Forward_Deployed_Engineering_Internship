import pytest

from app.core.exceptions import ExtractionError, FileValidationError
from app.ingestion.detector import detect_file_type
from app.ingestion.extractors import extract

MB = 1024 * 1024


def test_detects_three_formats(samples):
    assert detect_file_type(samples / "security_policy.pdf", "security_policy.pdf", MB) == "pdf"
    assert detect_file_type(samples / "sales_q3.csv", "sales_q3.csv", MB) == "csv"
    assert detect_file_type(samples / "employee_handbook.md", "employee_handbook.md", MB) == "markdown"


def test_rejects_empty_unsupported_spoofed(tmp_path, samples):
    empty = tmp_path / "a.csv"; empty.write_bytes(b"")
    with pytest.raises(FileValidationError):
        detect_file_type(empty, "a.csv", MB)
    exe = tmp_path / "a.exe"; exe.write_bytes(b"MZ..")
    with pytest.raises(FileValidationError):
        detect_file_type(exe, "a.exe", MB)
    fake = tmp_path / "fake.pdf"; fake.write_text("not a pdf")
    with pytest.raises(FileValidationError):
        detect_file_type(fake, "fake.pdf", MB)
    pdf_as_md = tmp_path / "x.md"; pdf_as_md.write_bytes((samples / "security_policy.pdf").read_bytes())
    with pytest.raises(FileValidationError):
        detect_file_type(pdf_as_md, "x.md", MB)
    big = tmp_path / "big.md"; big.write_text("a" * 2000)
    with pytest.raises(FileValidationError):
        detect_file_type(big, "big.md", 1000)


def test_pdf_extraction_pages(samples):
    r = extract(samples / "security_policy.pdf", "pdf")
    assert r.page_count == 3 and [s.page for s in r.segments] == [1, 2, 3]
    assert "multi-factor" in r.segments[0].text


def test_corrupted_pdf(tmp_path):
    bad = tmp_path / "bad.pdf"; bad.write_bytes(b"%PDF-1.4\ngarbage garbage")
    with pytest.raises(ExtractionError):
        extract(bad, "pdf")


def test_csv_rows_become_text(samples):
    r = extract(samples / "sales_q3.csv", "csv")
    assert r.segments[0].kind == "table"
    assert "account: Globex Inc" in r.segments[0].text and r.extra["rows"] == 5


def test_csv_empty_and_header_only(tmp_path):
    p = tmp_path / "h.csv"; p.write_text("a,b,c\n")
    with pytest.raises(ExtractionError):
        extract(p, "csv")


def test_csv_latin1_encoding(tmp_path):
    p = tmp_path / "l.csv"; p.write_bytes("name,city\nJosé,Zürich\n".encode("cp1252"))
    assert "Zürich" in extract(p, "csv").segments[0].text


def test_markdown_sections_and_frontmatter_stripped(samples):
    r = extract(samples / "employee_handbook.md", "markdown")
    sections = [s.section for s in r.segments]
    assert any("Leave Policy" in (x or "") for x in sections)
    assert not any("access_tier" in s.text for s in r.segments)
