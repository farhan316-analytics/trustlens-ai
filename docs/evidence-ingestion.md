# Evidence Ingestion (Day 1)

Covers FR-03 and US-03, and the source references that FR-04 needs.

## Flow

```mermaid
flowchart TD
    U[Upload in the Evidence tab] --> P[parsers.py: extract text and location]
    P --> M[evidence.py: metadata and SHA-256]
    M --> C[classifier.py: document type]
    C --> K[evidence.py: passages with sources]
    K --> J[(JSON in data/processed)]
```

## Source references

| File type | Reference |
|---|---|
| PDF | Page number |
| DOCX | Section heading, because Word files do not store page numbers |
| TXT | Line numbers |

Passages hold up to 180 words. Long ones overlap by 30 words.

## Acceptance criteria (US-03)

| Criterion | How it is met |
|---|---|
| Supported types and size limits are shown | Shown on the upload box |
| File name and page or section reference are kept | `source` field on every passage |
| Unsupported or unreadable files are reported | A clear message per file; other files still process |

## Not covered yet
- **Claims:** passages are extracted, but individual claims are not. This is planned with the governance engine.
- **Data sensitivity:** step 3 of the MVP user journey asks for it, but the assessment form does not collect it.
- **Scanned PDFs:** they are rejected because OCR is not included.
- **Encryption:** extracted text is saved unencrypted. Use synthetic documents in the public demo.

## Handover to Day 3
`to_chroma()` returns `ids`, `documents` and `metadatas`. Use `collection.add(**to_chroma(bundles))`.
