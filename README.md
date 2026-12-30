# TRUSTLENS AI
### Independent AI Assurance & Due Diligence Platform

**Tagline:** Trust what you can verify.

TRUSTLENS AI helps organisations assess the governance readiness, security posture and operational behaviour of internal and third-party AI applications. It connects documented controls, technical design evidence and observed behaviour to produce traceable findings and remediation guidance.

> **MVP status:** Day 3 of 10. Assessment intake, evidence ingestion and the governance engine work. The security engine is not yet implemented. Do not present this build as a functioning compliance or security scanner.

## Screenshots

**Home screen**

![Home screen](docs/screenshots/home.png)

**Creating an assessment**

![Assessment created](docs/screenshots/assessment.png)

**Reading evidence documents**

![Evidence extracted with sources](docs/screenshots/evidence.png)

**Governance check: a well-documented product**

![Governance check: a well-documented product](docs/screenshots/governance-good.png)

**Governance check: a risky product**

![Governance check: a risky product](docs/screenshots/governance-risky.png)

**The exact sentence behind each result**

![The exact sentence behind each result](docs/screenshots/governance-risky-evidence.png)

## Problem
AI procurement and deployment reviews are fragmented. Vendor claims, governance documents, architecture diagrams and security test results are often assessed separately. This makes it difficult to verify whether stated controls are implemented and effective.

## Proposed solution
A structured assessment workflow combining:
1. Governance and regulatory applicability review.
2. Evidence ingestion and traceability.
3. Authorised AI security testing.
4. Evidence-to-Behaviour Correlation.
5. Risk prioritisation and remediation.
6. Reassessment and regression history.

## Target users
- Organisations procuring third-party AI products.
- Organisations developing or operating internal AI applications.
- AI product owners, procurement teams, security teams, compliance teams and enterprise architects.

## MVP boundaries
The initial release will assess a deliberately scoped demonstration application using supplied documentation and an explicitly authorised test endpoint. It will not provide legal advice, certification, unrestricted internet scanning or a full penetration test.

## Run locally
1. Create and activate a Python virtual environment.
2. Install dependencies: `python -m pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and add keys only when required.
4. Run: `python app.py`

Open http://127.0.0.1:7860 and try the fictional files in `samples/`.

## Run tests
`python -m pip install -r requirements-dev.txt`, then `python -m pytest -q`

## Evidence ingestion (Day 1)
- Reads PDF, DOCX and TXT files up to 10 MB.
- Links every passage to its page, section or line numbers.
- Records metadata and a SHA-256 fingerprint, and skips duplicate files.
- Classifies documents with keyword rules and shows the phrases that matched.
- Exports passages as JSON, shaped for ChromaDB.

**Limits:** scanned PDFs need OCR first, classification matches English phrases only, and extracted text is saved unencrypted in `data/processed/`. Do not upload confidential files to a public deployment.

## Governance engine (Day 3)
- Checks documents against 14 versioned controls based on the NIST AI RMF, UAE AI Charter, UAE PDPL and OWASP Top 10 for LLM Applications 2026.
- Finds the relevant passages, then gives each control a status: Pass, Partial, Fail, Insufficient evidence or Not applicable.
- Backs every Pass, Partial and Fail with an exact quote and its source.
- Reports readiness and coverage separately, so missing evidence is never hidden.
- Offers an optional AI second opinion. Its quotes are checked against the documents, and it can never change a result.

Try `samples/risky/risky_vendor_policy.txt` to see failures.

**Limits:** Pass means the documents say it, not that the product does it. Checks look for known English wording, so unusual phrasing can be missed and a person should review the results. See `docs/governance-engine.md`.

## Project structure
| Path | Purpose |
|---|---|
| `app.py` | Gradio interface |
| `trustlens/assessment.py` | Assessment intake |
| `trustlens/parsers.py` | PDF, DOCX and TXT reading |
| `trustlens/classifier.py` | Document classification |
| `trustlens/evidence.py` | Metadata, passages and saving |
| `trustlens/knowledge.py` | Loads the control catalogue |
| `trustlens/retrieval.py` | Finds relevant passages, using ChromaDB |
| `trustlens/governance.py` | Applicability, statuses and scores |
| `trustlens/ai_review.py` | Optional AI second opinion |
| `knowledge/controls.json` | The control catalogue |
| `tests/`, `samples/`, `docs/` | Tests, fictional documents, product documentation |

See `docs/architecture.md` and `docs/roadmap.md`.

## Responsible use
Active security tests must only run against systems for which the operator has explicit authorisation. Findings must distinguish observed issues, inferred risks, governance gaps and missing evidence.

## Disclaimer
TRUSTLENS AI is an assessment-support prototype. It does not certify legal or regulatory compliance and does not replace qualified security testing, legal advice or independent audit.
