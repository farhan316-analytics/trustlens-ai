"""Day 1: turn a PDF, DOCX or TXT file into text segments.

A segment is a piece of text plus where it came from (page, section or lines).
Keeping the location is what lets a later finding say "see policy.pdf, page 2".
"""

import re
from pathlib import Path

from docx import Document
from docx.table import Table
from pydantic import BaseModel
from pypdf import PdfReader

SUPPORTED_TYPES = {".pdf": "PDF", ".docx": "DOCX", ".txt": "TXT"}
MAX_FILE_BYTES = 10 * 1024 * 1024


class IngestionError(ValueError):
    """A file could not be used. The message is safe to show to the user."""


class Segment(BaseModel):
    text: str
    location: str


class ParsedDocument(BaseModel):
    segments: list[Segment]
    title: str = ""
    author: str = ""
    page_count: int | None = None
    warnings: list[str] = []


def clean_text(text: str) -> str:
    """Collapse stray spaces and blank lines but keep line breaks."""
    text = text.replace("\x00", "").replace("\u00a0", " ")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def parse_pdf(path: Path) -> ParsedDocument:
    """One segment per page."""
    reader = PdfReader(path)
    if reader.is_encrypted and not reader.decrypt(""):
        raise IngestionError("This PDF is password protected. Remove the password and try again.")

    segments, empty_pages = [], []
    for number, page in enumerate(reader.pages, start=1):
        text = clean_text(page.extract_text() or "")
        if text:
            segments.append(Segment(text=text, location=f"page {number}"))
        else:
            empty_pages.append(number)

    if not segments:
        raise IngestionError("No text found. This looks like a scanned PDF, which needs OCR first.")
    warnings = []
    if empty_pages:
        pages = ", ".join(map(str, empty_pages))
        warnings.append(f"No text on page(s) {pages}. They may be images.")

    info = reader.metadata
    return ParsedDocument(
        segments=segments,
        title=str((info and info.title) or ""),
        author=str((info and info.author) or ""),
        page_count=len(reader.pages),
        warnings=warnings,
    )


def parse_docx(path: Path) -> ParsedDocument:
    """One segment per heading section. Word files do not store page numbers."""
    document = Document(str(path))
    segments: list[Segment] = []
    heading, buffer = "Introduction", []

    def flush() -> None:
        text = clean_text("\n".join(buffer))
        if text:
            segments.append(Segment(text=text, location=f'section "{heading}"'))
        buffer.clear()

    for block in document.iter_inner_content():  # paragraphs and tables, in order
        if isinstance(block, Table):
            for row in block.rows:
                buffer.append(" | ".join(cell.text.strip() for cell in row.cells))
            continue
        text = block.text.strip()
        if not text:
            continue
        style = (block.style.name if block.style else "") or ""
        if style.startswith(("Heading", "Title")):
            flush()
            heading = text
        buffer.append(text)
    flush()

    if not segments:
        raise IngestionError("No text found in this Word document.")
    props = document.core_properties
    return ParsedDocument(segments=segments, title=props.title or "", author=props.author or "")


def parse_txt(path: Path) -> ParsedDocument:
    """One segment per paragraph, located by line number."""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        encodings = ["utf-16"]
    else:
        encodings = ["utf-8-sig", "cp1252"]
    for encoding in encodings:
        try:
            content = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise IngestionError("Could not read this text file. Save it as UTF-8 and try again.")
    if "\x00" in content:
        raise IngestionError("This does not look like a text file.")

    segments, buffer, start = [], [], 1
    for number, line in enumerate([*content.splitlines(), ""], start=1):
        if line.strip():
            if not buffer:
                start = number
            buffer.append(line)
        elif buffer:
            segments.append(
                Segment(text=clean_text("\n".join(buffer)), location=f"lines {start}-{number - 1}")
            )
            buffer = []
    if not segments:
        raise IngestionError("This text file is empty.")
    return ParsedDocument(segments=segments)


PARSERS = {".pdf": parse_pdf, ".docx": parse_docx, ".txt": parse_txt}


def parse_document(path: str | Path) -> ParsedDocument:
    """Check the file, then send it to the right parser."""
    path = Path(path)
    extension = path.suffix.lower()
    if extension not in PARSERS:
        raise IngestionError(
            f"{extension or 'This file type'} is not supported. Use PDF, DOCX or TXT."
        )
    size = path.stat().st_size
    if size == 0:
        raise IngestionError("The file is empty.")
    if size > MAX_FILE_BYTES:
        raise IngestionError("The file is larger than 10 MB.")
    try:
        return PARSERS[extension](path)
    except IngestionError:
        raise
    except Exception as error:  # damaged files fail in many different ways
        kind = SUPPORTED_TYPES[extension]
        raise IngestionError(f"Could not read this file. Is it a valid {kind}?") from error
