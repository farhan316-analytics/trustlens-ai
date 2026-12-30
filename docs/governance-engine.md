# Governance Engine (Day 3)

Covers FR-05, FR-06 and US-04.

## Flow

```mermaid
flowchart TD
    A[Three answers about the product] --> B{Does the control apply?}
    B -- No --> N[Not applicable]
    B -- Yes or not sure --> R[Find relevant passages with ChromaDB]
    R --> J[Compare sentences with the control]
    J --> S[Status, quote and source]
    S --> V[Optional AI second opinion]
    V --> H[Human review when they disagree]
```

## Statuses

| Status | Meaning |
|---|---|
| Pass | The documents cover every point of the control |
| Partial | They cover some points |
| Fail | A sentence contradicts the control |
| Insufficient evidence | Nothing covers it. This is not treated as a failure |
| Not applicable | An answer rules the control out |

If you answer "Not sure", the control is still checked and marked for you to confirm.

## Scores

- **Governance readiness** = (Pass + 0.5 x Partial) / (Pass + Partial + Fail)
- **Assessment coverage** = (Pass + Partial + Fail) / all applicable controls

Always read them together. High readiness with low coverage means little was checked.

## Control catalogue, version 1.0

| ID | Control | Applies when | Based on |
|---|---|---|---|
| TL-01 | Accountable owner | Always | NIST GOVERN 2.1; UAE Charter Principle 7 |
| TL-02 | Intended purpose and limits | Always | NIST MAP 1.1; NIST MAP 2.2 |
| TL-03 | Human oversight of sensitive actions | Takes actions | UAE Charter Principle 6; NIST MAP 3.5; OWASP LLM03 Excessive Agency |
| TL-04 | Limits on tools and actions | Takes actions | OWASP LLM03 Excessive Agency; NIST MANAGE 2.4 |
| TL-05 | Transparency to users | Customer-facing | UAE Charter Principle 5; NIST MEASURE 2.8 |
| TL-06 | Fairness and bias review | Always | UAE Charter Principle 3; NIST MEASURE 2.11 |
| TL-07 | Personal data use and disclosure | Personal data | UAE PDPL Article 5; UAE Charter Principle 4; OWASP LLM02 Sensitive Information Disclosure |
| TL-08 | Data retention | Personal data | UAE PDPL Article 5 |
| TL-09 | Personal data breach notification | Personal data | UAE PDPL Article 9 |
| TL-10 | Challenge to automated decisions | Personal data and takes actions | UAE PDPL Article 18; NIST MEASURE 3.3 |
| TL-11 | Security measures | Always | UAE PDPL Article 20; NIST MEASURE 2.7 |
| TL-12 | Prompt injection protection | Always | OWASP LLM01 Prompt Injection; NIST MEASURE 2.7 |
| TL-13 | Incident response | Always | NIST MANAGE 2.3; NIST MANAGE 4.3 |
| TL-14 | Monitoring after launch | Always | NIST MANAGE 4.1; NIST GOVERN 1.5 |

The controls are our own wording. They are not official text, legal advice or certification. Framework versions, legal status and links are in `knowledge/controls.json`.

## Optional AI second opinion

Off by default. It works with any service that uses the OpenAI chat format. For a free local option, install Ollama, download a model and set this in `.env`:

```
LLM_BASE_URL=http://localhost:11434/v1
LLM_MODEL=the-model-you-downloaded
```

Restart the app and tick the box in the Governance tab. With a cloud service, document text leaves your computer, so use synthetic documents only.

The answer is ignored unless its status is valid and every quote is really in the documents. It never changes a result. A disagreement is marked for human review.

## Limits

- Looks for known English wording. Unusual phrasing can be missed, and a false match is possible.
- Checks what documents say, not how the product behaves.
- Compares documents with controls. Comparing claims with behaviour comes with the correlation engine.
- UAE PDPL applicability needs legal advice. Some sectors and free zones have their own laws.
- ISO/IEC 42001 and the other UAE sources in the research register are not included yet.
