"""Day 3: check the evidence against each control and explain the result.

A result only ever says what the DOCUMENTS say. Whether the product really
behaves that way is tested by the security and correlation engines later.
"""

import re
from collections.abc import Callable

from pydantic import BaseModel

from trustlens.ai_review import AIReview, AIUnavailable, ask_model
from trustlens.evidence import EvidenceBundle, to_chroma
from trustlens.knowledge import Catalogue, Control, load_catalogue
from trustlens.retrieval import EvidenceIndex, Passage

PASS = "Pass"
PARTIAL = "Partial"
FAIL = "Fail"
NOT_APPLICABLE = "Not applicable"
INSUFFICIENT = "Insufficient evidence"

YES, NO, NOT_SURE = "Yes", "No", "Not sure"
CONDITION_TEXT = {
    "personal_data": "handles personal data",
    "takes_actions": "can take actions by itself",
    "customer_facing": "deals directly with customers or the public",
}

# If these words come just before a match, the document is not really claiming it.
# The check stops at words such as "and" or "unless", which start a new idea.
SAME_IDEA = r"\b(?:(?!\b(?:and|but|after|until|unless|once)\b)[\w ,'-]){0,60}$"
NOT_A_CLAIM = re.compile(
    r"\b(no|not|without|lacks?|isn't|aren't|don't|doesn't|plans? to|intends? to|aims? to|hopes? to)"
    + SAME_IDEA,
    re.IGNORECASE,
)
# "Never sends refunds without approval" is good practice, not a contradiction.
NOT_A_CONFLICT = re.compile(
    r"\b(no|not|never|cannot|nobody|isn't|aren't|don't|doesn't)" + SAME_IDEA, re.IGNORECASE
)


class Citation(BaseModel):
    """A sentence from the documents that supports a point."""

    point: str
    quote: str
    source: str
    chunk_id: str


class ControlResult(BaseModel):
    control_id: str
    title: str
    applicability: str
    rationale: str
    status: str
    explanation: str
    citations: list[Citation] = []
    missing: list[str] = []
    references: list[str] = []
    remediation: str = ""
    ai_review: AIReview | None = None
    needs_review: bool = False


class GovernanceReport(BaseModel):
    catalogue_version: str
    answers: dict[str, str]
    results: list[ControlResult]
    counts: dict[str, int]
    readiness: int | None
    coverage: int | None
    ai_note: str = ""


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text) if part.strip()]


def matches(patterns: list[str], sentence: str, cancelled_by: re.Pattern) -> bool:
    """True if a pattern is found and the words before it do not cancel it."""
    for pattern in patterns:
        for found in re.finditer(pattern, sentence, re.IGNORECASE):
            if not cancelled_by.search(sentence[: found.start()]):
                return True
    return False


def check_applicability(control: Control, answers: dict[str, str]) -> tuple[str, str]:
    """Decide if a control applies, and say why."""
    if not control.applies_when:
        return "Applicable", "Baseline control for every AI product."
    for condition in control.applies_when:
        if answers.get(condition) == NO:
            return (
                NOT_APPLICABLE,
                f"You said the product is not one that {CONDITION_TEXT[condition]}.",
            )
    unsure = [c for c in control.applies_when if answers.get(c) != YES]
    if unsure:
        text = " and ".join(CONDITION_TEXT[c] for c in unsure)
        return "To confirm", f"Checked anyway. Please confirm whether the product {text}."
    text = " and ".join(CONDITION_TEXT[c] for c in control.applies_when)
    return "Applicable", f"You said the product {text}."


def find_passages(control: Control, index: EvidenceIndex) -> list[Passage]:
    """Search once for the control and once for each point it needs. Merge the results."""
    queries = [f"{control.title} {control.search_query}"]
    queries += [criterion.description for criterion in control.criteria]
    best: dict[str, Passage] = {}
    for query in queries:
        for passage in index.search(query):
            known = best.get(passage.chunk_id)
            if known is None or passage.similarity > known.similarity:
                best[passage.chunk_id] = passage
    return sorted(best.values(), key=lambda passage: -passage.similarity)


def judge(control: Control, passages: list[Passage]) -> dict:
    """Compare passages with the control's criteria. Returns status and evidence."""
    sentences = [(s, p) for p in passages for s in split_sentences(p.text)]

    conflicts = [
        Citation(point="conflicts with the control", quote=s, source=p.source, chunk_id=p.chunk_id)
        for s, p in sentences
        if matches(control.conflict_patterns, s, NOT_A_CONFLICT)
    ]
    conflict_quotes = {citation.quote for citation in conflicts}

    citations, missing = [], []
    for criterion in control.criteria:
        for sentence, passage in sentences:
            if sentence not in conflict_quotes and matches(
                criterion.patterns, sentence, NOT_A_CLAIM
            ):
                citations.append(
                    Citation(
                        point=criterion.description,
                        quote=sentence,
                        source=passage.source,
                        chunk_id=passage.chunk_id,
                    )
                )
                break
        else:
            missing.append(criterion.description)

    if conflicts:
        status = FAIL
        explanation = f"The documents contradict this control ({conflicts[0].source})."
        if citations:
            explanation += (
                " Other passages support it, so a person should check which one is right."
            )
    elif not citations:
        status = INSUFFICIENT
        explanation = (
            "Nothing in the documents covers this. "
            "That is a gap in evidence, not proof of a problem."
        )
    else:
        status = PARTIAL if missing else PASS
        found = "; ".join(f"{c.point} ({c.source})" for c in citations)
        explanation = f"Found: {found}."
        if missing:
            explanation += f" Not found: {'; '.join(missing)}."
    return {
        "status": status,
        "explanation": explanation,
        "citations": conflicts + citations,
        "missing": missing,
        "needs_review": bool(conflicts and citations),
    }


def summarise(results: list[ControlResult]) -> tuple[dict[str, int], int | None, int | None]:
    """Readiness and coverage stay separate, so missing evidence is never hidden."""
    order = [PASS, PARTIAL, FAIL, INSUFFICIENT, NOT_APPLICABLE]
    counts = {status: sum(r.status == status for r in results) for status in order}
    with_evidence = counts[PASS] + counts[PARTIAL] + counts[FAIL]
    applicable = with_evidence + counts[INSUFFICIENT]
    readiness = coverage = None
    if with_evidence:
        readiness = round(100 * (counts[PASS] + 0.5 * counts[PARTIAL]) / with_evidence)
    if applicable:
        coverage = round(100 * with_evidence / applicable)
    return counts, readiness, coverage


def assess_governance(
    bundles: list[EvidenceBundle],
    answers: dict[str, str],
    use_ai: bool = False,
    catalogue: Catalogue | None = None,
    ask: Callable[[Control, list[Passage]], AIReview] = ask_model,
    progress: Callable[[float, str], None] = lambda *_: None,
) -> GovernanceReport:
    """Run every control: does it apply, what do the documents say, and where."""
    catalogue = catalogue or load_catalogue()
    names = {framework.id: framework.name for framework in catalogue.frameworks}
    results, ai_note = [], ""

    with EvidenceIndex(to_chroma(bundles)) as index:
        for number, control in enumerate(catalogue.controls):
            progress(number / len(catalogue.controls), control.title)
            applicability, rationale = check_applicability(control, answers)
            base = {
                "control_id": control.id,
                "title": control.title,
                "applicability": applicability,
                "rationale": rationale,
                "references": [f"{names[r.framework]}, {r.clause}" for r in control.references],
                "remediation": control.remediation,
            }
            if applicability == NOT_APPLICABLE:
                results.append(ControlResult(**base, status=NOT_APPLICABLE, explanation=rationale))
                continue

            passages = find_passages(control, index)
            result = ControlResult(**base, **judge(control, passages))
            if use_ai and passages:
                try:
                    result.ai_review = ask(control, passages)
                except AIUnavailable as error:
                    use_ai, ai_note = False, f"AI second opinion stopped: {error}"
                else:
                    review = result.ai_review
                    if review.accepted and review.status != result.status:
                        result.needs_review = True
            results.append(result)

    counts, readiness, coverage = summarise(results)
    return GovernanceReport(
        catalogue_version=catalogue.version,
        answers=answers,
        results=results,
        counts=counts,
        readiness=readiness,
        coverage=coverage,
        ai_note=ai_note,
    )
