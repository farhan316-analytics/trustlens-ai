"""Day 1 tests: evidence ingestion."""

import json
from pathlib import Path

import pytest
from docx import Document
from pypdf import PdfWriter

from trustlens.assessment import new_assessment
from trustlens.classifier import UNCLASSIFIED, classify
from trustlens.evidence import (
    CHUNK_WORDS,
    chunk_segments,
    ingest,
    ingest_many,
    save_assessment,
    to_chroma,
)
from trustlens.parsers import IngestionError, Segment, parse_document

SAMPLES = Path(__file__).parent.parent / "samples"


@pytest.fixture
def assessment():
    return new_assessment("Support Agent", "Internal AI application", "Support", True)


@pytest.mark.parametrize(
    ("filename", "category", "location"),
    [
        ("ai_governance_policy.pdf", "AI governance policy", "page 1"),
        ("product_overview.docx", "Product documentation", "section"),
        ("security_controls.txt", "Security documentation", "lines"),
    ],
)
def test_samples_are_parsed_and_classified(assessment, filename, category, location):
    bundle = ingest(SAMPLES / filename, assessment)
    assert bundle.evidence.category == category
    assert bundle.evidence.word_count > 50
    assert location in bundle.chunks[0].location
    assert bundle.chunks[0].source.startswith(filename)


def test_docx_tables_are_extracted(tmp_path):
    document = Document()
    document.add_heading("Controls", 1)
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text, table.cell(0, 1).text = "Owner", "Risk team"
    document.save(tmp_path / "t.docx")
    segment = parse_document(tmp_path / "t.docx").segments[0]
    assert "Owner | Risk team" in segment.text
    assert segment.location == 'section "Controls"'


def test_txt_line_numbers(tmp_path):
    path = tmp_path / "a.txt"
    path.write_text("one\ntwo\n\nthree", encoding="utf-8")
    assert [s.location for s in parse_document(path).segments] == ["lines 1-2", "lines 4-4"]


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp1252"])
def test_txt_encodings(tmp_path, encoding):
    path = tmp_path / "a.txt"
    path.write_bytes("Café policy".encode(encoding))
    assert parse_document(path).segments[0].text == "Café policy"


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("a.xlsx", b"x", "not supported"),
        ("a.txt", b"", "empty"),
        ("a.txt", b"  \n ", "empty"),
        ("a.pdf", b"not a pdf", "valid PDF"),
        ("a.docx", b"not a docx", "valid DOCX"),
    ],
)
def test_bad_files_give_clear_errors(tmp_path, name, content, message):
    path = tmp_path / name
    path.write_bytes(content)
    with pytest.raises(IngestionError, match=message):
        parse_document(path)


def test_scanned_pdf_is_reported(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.write(tmp_path / "scan.pdf")
    with pytest.raises(IngestionError, match="OCR"):
        parse_document(tmp_path / "scan.pdf")


def test_password_protected_pdf_is_reported(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)
    writer.encrypt("secret", algorithm="RC4-128")
    writer.write(tmp_path / "locked.pdf")
    with pytest.raises(IngestionError, match="password"):
        parse_document(tmp_path / "locked.pdf")


def test_chunks_cover_all_words_with_overlap():
    words = [f"w{i}" for i in range(400)]
    chunks = chunk_segments([Segment(text=" ".join(words), location="page 1")], "EV-1", "a.pdf")
    assert {w for c in chunks for w in c.text.split()} == set(words)
    assert all(len(c.text.split()) <= CHUNK_WORDS for c in chunks)
    assert chunks[0].text.split()[-1] in chunks[1].text.split()


def test_unknown_text_is_unclassified():
    assert classify("The cat sat on the mat.").category == UNCLASSIFIED


def test_business_use_is_required():
    with pytest.raises(ValueError, match="business use"):
        new_assessment("Agent", "Internal AI application", " ", True)


def test_one_bad_file_does_not_stop_others_and_duplicates_are_skipped(assessment, tmp_path):
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"broken")
    good = str(SAMPLES / "security_controls.txt")
    bundles, messages = ingest_many([str(bad), good, good], assessment, [])
    assert len(bundles) == 1
    assert [m[0] for m in messages] == ["❌", "✅", "⚠"]


def test_saved_json_is_ready_for_chromadb(assessment, tmp_path):
    bundles, _ = ingest_many([str(p) for p in sorted(SAMPLES.glob("*.*"))], assessment, [])
    data = to_chroma(bundles)
    assert len(data["ids"]) == len(set(data["ids"])) == len(data["documents"])
    saved = json.loads(save_assessment(assessment, bundles, tmp_path).read_text(encoding="utf-8"))
    assert saved["chunks"] == data
    assert len(saved["evidence"]) == 3
