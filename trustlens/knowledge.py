"""Day 3: load the control catalogue, which is the app's rulebook."""

import re
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, field_validator, model_validator

CATALOGUE_PATH = Path(__file__).parent.parent / "knowledge" / "controls.json"
CONDITIONS = ("personal_data", "takes_actions", "customer_facing")


class Framework(BaseModel):
    id: str
    name: str
    version: str
    jurisdiction: str
    nature: str
    scope: str
    url: str


class Reference(BaseModel):
    framework: str
    clause: str


class Criterion(BaseModel):
    """One point the documents should cover, and the wording that shows it."""

    description: str
    patterns: list[str]


class Control(BaseModel):
    id: str
    title: str
    requirement: str
    search_query: str
    applies_when: list[str]
    references: list[Reference]
    criteria: list[Criterion]
    conflict_patterns: list[str]
    evidence_expected: str
    remediation: str

    @field_validator("applies_when")
    @classmethod
    def known_conditions(cls, value: list[str]) -> list[str]:
        unknown = set(value) - set(CONDITIONS)
        if unknown:
            raise ValueError(f"Unknown condition: {unknown}")
        return value


class Catalogue(BaseModel):
    catalogue: str
    version: str
    date: str
    note: str
    frameworks: list[Framework]
    controls: list[Control]

    @model_validator(mode="after")
    def check_catalogue(self):
        """Stop at start-up if the rulebook has a mistake in it."""
        known = {framework.id for framework in self.frameworks}
        ids = [control.id for control in self.controls]
        if len(ids) != len(set(ids)):
            raise ValueError("Control IDs must be unique.")
        for control in self.controls:
            if not control.criteria:
                raise ValueError(f"{control.id} has no criteria.")
            for reference in control.references:
                if reference.framework not in known:
                    raise ValueError(f"{control.id} uses unknown framework {reference.framework}")
            patterns = [p for criterion in control.criteria for p in criterion.patterns]
            for pattern in patterns + control.conflict_patterns:
                re.compile(pattern)
        return self


@lru_cache
def load_catalogue() -> Catalogue:
    return Catalogue.model_validate_json(CATALOGUE_PATH.read_text(encoding="utf-8"))
