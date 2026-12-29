# Architecture and Product Decision Log

| ID | Date | Decision | Rationale | Status |
|---|---|---|---|---|
| ADR-001 | 2026-12-26 | Build one platform with two assessment journeys | Shared evidence and risk engine supports internal and third-party use | Accepted |
| ADR-002 | 2026-12-26 | Make Evidence-to-Behaviour Correlation the core differentiator | Connects governance claims, technical design and observed behaviour | Accepted |
| ADR-003 | 2026-12-26 | Use LangGraph for orchestration | Explicit state, control flow and human approval gates | Accepted |
| ADR-004 | 2026-12-26 | Keep four assessment dimensions separate | Avoids hiding evidence gaps and coverage limitations in one score | Accepted |
| ADR-005 | 2026-12-26 | Limit active security tests to authorised targets | Prevents unauthorised or disruptive testing | Accepted |
| ADR-006 | 2026-12-26 | Defer fine-tuning | Establish baseline quality with prompting, retrieval, rules and evaluations first | Accepted |
| ADR-007 | 2026-12-30 | Keep each passage inside one page, section or paragraph | Every source reference stays exact, at the cost of some short passages | Proposed |
| ADR-008 | 2026-12-30 | Classify documents with keyword rules instead of an LLM | Free, repeatable and explainable; misses unusual wording and non-English text | Proposed |
| ADR-009 | 2026-12-30 | Identify files by SHA-256 | Detects duplicates and changed files | Proposed |
| ADR-010 | 2026-12-30 | Export ChromaDB-ready JSON now and add ChromaDB on Day 3 | Nothing searches the passages yet | Proposed |
| ADR-011 | 2026-12-30 | Require Gradio 6 | The theme setting moved from Blocks to launch() in that version | Proposed |

## Change process
Record material changes to product scope, architecture, security boundaries or scoring methodology here. Include the reason and impact.
