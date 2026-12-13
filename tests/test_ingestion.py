import pytest
from docx import Document
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate

from agentic_pm.ingestion import ingest_file
from agentic_pm.ingestion.chunker import split_markdown
from agentic_pm.ingestion.parser import (
    EmptyDocumentError,
    InvalidDocumentError,
    UnsupportedFormatError,
    to_markdown,
)

SPEC = """# Library System

Intro text.

# 1. Introduction

The library wants a web app.

# 2. Functional requirements

## 2.1 Catalogue

Librarians can add books.

| ID | Requirement |
| --- | --- |
| FR-1 | Add a book |

## 2.2 Loans

Members can borrow books.
"""


def test_sections_keep_their_hierarchy():
    chunks = split_markdown(SPEC)
    paths = [c.section_path for c in chunks]
    assert ["Library System"] in paths
    assert ["2. Functional requirements", "2.1 Catalogue"] in [p[-2:] for p in paths]
    loans = next(c for c in chunks if c.heading == "2.2 Loans")
    assert loans.section_number == "2.2"
    assert "borrow" in loans.text


def test_table_stays_in_its_chunk():
    chunk = next(c for c in split_markdown(SPEC) if c.heading == "2.1 Catalogue")
    assert chunk.has_table
    assert "FR-1" in chunk.text


def test_chunk_order_is_sequential():
    chunks = split_markdown(SPEC)
    assert [c.order for c in chunks] == list(range(len(chunks)))


def test_long_section_is_split_but_keeps_its_path():
    text = "# Big\n\n" + "\n\n".join(f"Paragraph number {i}. " + "word " * 40 for i in range(30))
    chunks = split_markdown(text, max_chars=500)
    assert len(chunks) > 1
    assert all(len(c.text) <= 500 for c in chunks)
    assert all(c.section_path == ["Big"] for c in chunks)


def test_long_table_repeats_its_header():
    rows = "\n".join(f"| FR-{i} | Requirement number {i} |" for i in range(60))
    chunks = split_markdown("# T\n\n| ID | Req |\n| --- | --- |\n" + rows, max_chars=400)
    assert len(chunks) > 1
    assert all(c.text.startswith("| ID | Req |") for c in chunks)


def test_numbered_headings_are_detected_without_markdown_headings():
    text = "1. Introduction\nThe library wants an app.\n2. Constraints\nMust run on Linux.\n"
    chunks = split_markdown(text)
    assert [c.heading for c in chunks] == ["1. Introduction", "2. Constraints"]
    assert chunks[1].section_number == "2"


def test_headings_inside_code_fences_are_ignored():
    text = "# Real\n\n```\n# not a heading\n```\n\nafter"
    chunks = split_markdown(text)
    assert [c.heading for c in chunks] == ["Real"]


def test_with_context_prefixes_the_section_path():
    chunk = next(c for c in split_markdown(SPEC) if c.heading == "2.2 Loans")
    assert chunk.with_context().startswith("2. Functional requirements > 2.2 Loans")


def test_markdown_file_is_ingested(tmp_path):
    path = tmp_path / "spec.md"
    path.write_text(SPEC, encoding="utf-8")
    assert len(ingest_file(path)) >= 4


def test_docx_file_is_ingested(tmp_path):
    doc = Document()
    doc.add_heading("1. Introduction", 1)
    doc.add_paragraph("The library wants a web app.")
    doc.add_heading("2. Constraints", 1)
    doc.add_paragraph("Must run on Linux.")
    path = tmp_path / "spec.docx"
    doc.save(path)
    assert [c.heading for c in ingest_file(path)] == ["1. Introduction", "2. Constraints"]


def test_pdf_file_is_ingested(tmp_path):
    styles = getSampleStyleSheet()
    path = tmp_path / "spec.pdf"
    SimpleDocTemplate(str(path), pagesize=A4).build(
        [
            Paragraph("1. Introduction", styles["Heading1"]),
            Paragraph("The library wants a web app.", styles["Normal"]),
            Paragraph("2. Constraints", styles["Heading1"]),
            Paragraph("Must run on Linux.", styles["Normal"]),
        ]
    )
    headings = [c.heading for c in ingest_file(path)]
    assert "1. Introduction" in headings
    assert "2. Constraints" in headings


def test_unsupported_format_is_rejected(tmp_path):
    path = tmp_path / "spec.exe"
    path.write_bytes(b"x")
    with pytest.raises(UnsupportedFormatError):
        to_markdown(path)


def test_empty_document_is_rejected(tmp_path):
    path = tmp_path / "empty.md"
    path.write_text("   \n", encoding="utf-8")
    with pytest.raises(EmptyDocumentError):
        to_markdown(path)


@pytest.mark.parametrize("name", ["fake.docx", "fake.pdf"])
def test_file_whose_content_does_not_match_its_extension_is_rejected(tmp_path, name):
    path = tmp_path / name
    path.write_bytes(b"this is plain text, not a real document")
    with pytest.raises(InvalidDocumentError):
        to_markdown(path)
