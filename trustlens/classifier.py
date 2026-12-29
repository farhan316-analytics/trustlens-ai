"""Day 1: decide what kind of document was uploaded.

This is rule-based, not AI. It counts known phrases, so every result can be
explained by the phrases that matched. An LLM can replace it later.
"""

import re

from pydantic import BaseModel

UNCLASSIFIED = "Unclassified"
MIN_SCORE = 3

# Weight 3 = strong sign of this document type, 1 = weak sign.
RULES: dict[str, dict[str, int]] = {
    "AI governance policy": {
        "ai governance": 3, "responsible ai": 3, "acceptable use": 2, "human oversight": 2,
        "accountability": 1, "ethics": 1, "fairness": 1, "transparency": 1, "policy": 1,
    },
    "Privacy / data protection": {
        "privacy policy": 3, "privacy notice": 3, "data protection": 2, "data subject": 3,
        "personal data": 2, "retention period": 2, "consent": 1, "gdpr": 2, "pdpl": 2,
    },
    "Security documentation": {
        "security controls": 3, "penetration test": 3, "incident response": 2, "encryption": 2,
        "access control": 2, "vulnerability": 2, "prompt injection": 2, "authentication": 1,
    },
    "Risk assessment": {
        "risk assessment": 3, "risk register": 3, "impact assessment": 3, "residual risk": 3,
        "likelihood": 2, "mitigation": 1, "risk owner": 2,
    },
    "Model / system card": {
        "model card": 3, "system card": 3, "training data": 2, "intended use": 2,
        "evaluation results": 2, "known limitations": 2, "benchmark": 1,
    },
    "Product documentation": {
        "user guide": 3, "product overview": 3, "release notes": 3, "key features": 2,
        "integrations": 2, "getting started": 2, "api": 1, "features": 1,
    },
    "Contract / vendor agreement": {
        "service level agreement": 3, "governing law": 3, "limitation of liability": 3,
        "termination": 2, "this agreement": 2, "indemnif": 2, "supplier": 1,
    },
}  # fmt: skip


class Classification(BaseModel):
    category: str
    confidence: str
    matched_terms: list[str]


def classify(text: str, filename: str = "") -> Classification:
    """Return the best category, a confidence level and the phrases behind it."""
    body = text.lower()
    name = re.sub(r"[_\-.]+", " ", filename.lower())
    results = []
    for category, terms in RULES.items():
        score, matched = 0, []
        for term, weight in terms.items():
            pattern = r"\b" + re.escape(term)
            pattern += "" if term == "indemnif" else r"\b"
            hits = min(len(re.findall(pattern, body)), 3)  # cap so one word cannot dominate
            if re.search(pattern, name):
                hits += 2
            if hits:
                score += hits * weight
                matched.append(term)
        results.append((score, category, matched))

    results.sort(key=lambda item: item[0], reverse=True)
    (best, category, matched), (second, _, _) = results[0], results[1]
    if best < MIN_SCORE:
        return Classification(category=UNCLASSIFIED, confidence="Low", matched_terms=matched)
    if best >= 8 and best >= 2 * second:
        confidence = "High"
    elif best >= 5 and best > second:
        confidence = "Medium"
    else:
        confidence = "Low"
    return Classification(category=category, confidence=confidence, matched_terms=matched)
