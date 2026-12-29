"""Day 1: create an assessment (the case file everything else hangs off)."""

from datetime import UTC, datetime
from uuid import uuid4

from pydantic import BaseModel, Field


class Assessment(BaseModel):
    """One product being assessed."""

    assessment_id: str = Field(default_factory=lambda: f"TL-{uuid4().hex[:12].upper()}")
    product_name: str
    assessment_type: str
    business_use: str
    scope_confirmed: bool
    created_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds"))


def new_assessment(
    product_name: str, assessment_type: str, business_use: str, scope_confirmed: bool
) -> Assessment:
    """Check the form values and return an Assessment. Raises ValueError if invalid."""
    if not product_name.strip():
        raise ValueError("Enter an AI product name to create an assessment.")
    if not scope_confirmed:
        raise ValueError(
            "Assessment not created. Confirm that you own the target system "
            "or have explicit written authorisation to assess it."
        )
    if not business_use.strip():
        raise ValueError("Describe the intended business use before creating the assessment.")
    return Assessment(
        product_name=product_name.strip(),
        assessment_type=assessment_type,
        business_use=business_use.strip(),
        scope_confirmed=True,
    )
