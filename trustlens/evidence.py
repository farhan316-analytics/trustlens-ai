"""Day 1: the evidence record, its chunks, and saving them to disk."""

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel

from trustlens.assessment import Assessment
from trustlens.classifier import classify
from trustlens.parsers import SUPPORTED_TYPES, IngestionError, Segment, parse_document

DATA_DIR = Path("data") / "processed"
CHUNK_WORDS = 180
OVERLAP_WORDS = 30


class Evidence(BaseModel):
    """Metadata: what the file is and how to prove it has not changed."""

    evidence_id: str
    assessment_id: str
    filename: str
    file_type: str
    size_bytes: int
    sha256: str
    uploaded_at: str
    title: str
    author: str
    page_count: int | None
    word_count: int
    category: str
    confidence: str
    matched_terms: list[str]
    warnings: list[str]


class Chunk(BaseModel):
    """A short passage ready for search, with its source reference."""

    chunk_id: str
    text: str
    source: str
    location: str


class EvidenceBundle(BaseModel):
    evidence: Evidence
    chunks: list[Chunk]


def chunk_segments(segments: list[Segment], evidence_id: str, filename: str) -> list[Chunk]:
    """Split long segments into overlapping chunks. Never mixes two locations."""
    chunks: list[Chunk] = []
    step = CHUNK_WORDS - OVERLAP_WORDS
    for segment in segments:
        words = segment.text.split()
        for start in range(0, len(words), step):
            chunks.append(
                Chunk(
                    chunk_id=f"{evidence_id}-C{len(chunks) + 1:03d}",
                    text=" ".join(words[start : start + CHUNK_WORDS]),
                    source=f"{filename}, {segment.location}",
                    location=segment.location,
                )
            )
            if start + CHUNK_WORDS >= len(words):
                break
    return chunks


def ingest(path: str | Path, assessment: Assessment) -> EvidenceBundle:
    """Full pipeline for one file: parse, describe, classify, chunk."""
    path = Path(path)
    parsed = parse_document(path)
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    evidence_id = f"EV-{digest[:10].upper()}"
    full_text = "\n\n".join(segment.text for segment in parsed.segments)
    label = classify(full_text, path.stem)

    evidence = Evidence(
        evidence_id=evidence_id,
        assessment_id=assessment.assessment_id,
        filename=path.name,
        file_type=SUPPORTED_TYPES[path.suffix.lower()],
        size_bytes=len(raw),
        sha256=digest,
        uploaded_at=datetime.now(UTC).isoformat(timespec="seconds"),
        title=parsed.title,
        author=parsed.author,
        page_count=parsed.page_count,
        word_count=len(full_text.split()),
        category=label.category,
        confidence=label.confidence,
        matched_terms=label.matched_terms,
        warnings=parsed.warnings,
    )
    chunks = chunk_segments(parsed.segments, evidence_id, path.name)
    return EvidenceBundle(evidence=evidence, chunks=chunks)


def ingest_many(
    paths: list[str], assessment: Assessment, existing: list[EvidenceBundle]
) -> tuple[list[EvidenceBundle], list[str]]:
    """Ingest several files. One bad file never stops the others."""
    bundles, messages = list(existing), []
    seen = {bundle.evidence.sha256 for bundle in bundles}
    for path in paths:
        name = Path(path).name
        try:
            bundle = ingest(path, assessment)
        except IngestionError as error:
            messages.append(f"❌ {name}: {error}")
            continue
        if bundle.evidence.sha256 in seen:
            messages.append(f"⚠️ {name}: already added, skipped.")
            continue
        seen.add(bundle.evidence.sha256)
        bundles.append(bundle)
        messages.append(f"✅ {name}: {len(bundle.chunks)} passages extracted.")
        messages.extend(f"⚠️ {name}: {warning}" for warning in bundle.evidence.warnings)
    return bundles, messages


def to_chroma(bundles: list[EvidenceBundle]) -> dict[str, list]:
    """Shape the chunks for ChromaDB: collection.add(**to_chroma(bundles))."""
    output: dict[str, list] = {"ids": [], "documents": [], "metadatas": []}
    for bundle in bundles:
        for chunk in bundle.chunks:
            output["ids"].append(chunk.chunk_id)
            output["documents"].append(chunk.text)
            output["metadatas"].append(
                {
                    "assessment_id": bundle.evidence.assessment_id,
                    "evidence_id": bundle.evidence.evidence_id,
                    "category": bundle.evidence.category,
                    "source": chunk.source,
                    "location": chunk.location,
                }
            )
    return output


def save_assessment(
    assessment: Assessment,
    bundles: list[EvidenceBundle],
    data_dir: Path | None = None,
    governance: BaseModel | None = None,
) -> Path:
    """Write the assessment, evidence, chunks and any governance report to one JSON file."""
    folder = data_dir or DATA_DIR
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{assessment.assessment_id}.json"
    payload = {
        "assessment": assessment.model_dump(),
        "evidence": [bundle.evidence.model_dump() for bundle in bundles],
        "chunks": to_chroma(bundles),
    }
    if governance is not None:
        payload["governance"] = governance.model_dump()
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
