"""Data model of the analysis: project profile, clarification questions and critic review.

Ids are optional in model output: the LLM may leave them out and `assign_ids` fills them in
deterministically, so ids stay stable across revisions and never collide.
"""

import re
from collections.abc import Callable
from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Quote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=400)]

NfrCategory = Literal[
    "performance", "security", "privacy", "availability", "accessibility", "usability", "other"
]

# The checklist the Critic applies. Single source of truth: prompts and tests use this dict.
CHECKLIST: dict[str, str] = {
    "traceability": "Every goal, persona, requirement, constraint and out-of-scope item cites a "
    "source whose quote really appears in the specification.",
    "no_invention": "Nothing in the profile is invented: each item is supported by the "
    "specification or recorded as an explicit assumption.",
    "classification": "Requirements are correctly classified as functional or non-functional, "
    "one requirement per statement.",
    "measurable_nfr": "Every non-functional requirement is measurable, or a clarification "
    "question asks for a measurable target.",
    "ambiguity_coverage": "Vague, unquantified or undefined wording in the specification is "
    "covered by a clarification question.",
    "contradiction_coverage": "Passages of the specification that disagree are covered by a "
    "contradiction question citing both passages.",
    "completeness": "Goals, personas and requirements of the specification are not missing; "
    "every persona has at least one goal or requirement.",
    "scope_and_assumptions": "Out-of-scope items and assumptions are recorded explicitly.",
    "question_quality": "Clarification questions are specific, answerable, cite their sources, "
    "explain why they matter and are ordered by impact.",
}

_PREFIX = {
    "goals": "G",
    "personas": "P",
    "constraints": "C",
    "assumptions": "A",
    "out_of_scope": "OOS",
    "questions": "Q",
}
_ID_PATTERN = re.compile(r"^([A-Z]+)-(\d+)$")


class SourceRef(BaseModel):
    """Where in the specification an item comes from."""

    section: str | None = None
    heading: ShortText
    quote: Quote


class Goal(BaseModel):
    id: str | None = None
    statement: Text
    sources: list[SourceRef] = Field(min_length=1)


class Persona(BaseModel):
    id: str | None = None
    name: ShortText
    description: Text
    sources: list[SourceRef] = Field(min_length=1)


class Requirement(BaseModel):
    id: str | None = None
    kind: Literal["functional", "non_functional"]
    category: NfrCategory | None = None
    statement: Text
    actor: ShortText | None = None
    sources: list[SourceRef] = Field(min_length=1)

    @model_validator(mode="after")
    def category_matches_kind(self) -> Self:
        if self.kind == "non_functional" and self.category is None:
            raise ValueError("a non-functional requirement needs a category")
        if self.kind == "functional" and self.category is not None:
            raise ValueError("a functional requirement has no category")
        return self


class Constraint(BaseModel):
    id: str | None = None
    statement: Text
    sources: list[SourceRef] = Field(min_length=1)


class OutOfScope(BaseModel):
    id: str | None = None
    statement: Text
    sources: list[SourceRef] = Field(min_length=1)


class Assumption(BaseModel):
    id: str | None = None
    statement: Text
    basis: Text


class ClarificationQuestion(BaseModel):
    id: str | None = None
    kind: Literal["ambiguity", "contradiction", "gap"]
    question: Text
    why: Text
    severity: Literal["high", "medium", "low"] = "medium"
    sources: list[SourceRef] = Field(default_factory=list)
    options: list[ShortText] = Field(default_factory=list, max_length=5)
    related_ids: list[str] = Field(default_factory=list)
    status: Literal["open", "answered"] = "open"
    answer: Text | None = None

    @model_validator(mode="after")
    def check_shape(self) -> Self:
        if self.kind == "contradiction" and len(self.sources) < 2:
            raise ValueError("a contradiction question must cite both passages")
        if self.kind == "ambiguity" and not self.sources:
            raise ValueError("an ambiguity question must cite the vague passage")
        if self.status == "answered" and not self.answer:
            raise ValueError("an answered question needs its answer")
        return self


class ProjectProfile(BaseModel):
    project_name: ShortText
    summary: Text
    language: Literal["en", "fr"]
    goals: list[Goal] = Field(min_length=1)
    personas: list[Persona] = Field(default_factory=list)
    requirements: list[Requirement] = Field(min_length=1)
    constraints: list[Constraint] = Field(default_factory=list)
    assumptions: list[Assumption] = Field(default_factory=list)
    out_of_scope: list[OutOfScope] = Field(default_factory=list)
    questions: list[ClarificationQuestion] = Field(default_factory=list)

    def assign_ids(self) -> Self:
        """Return a copy where every missing id is filled in; existing ids are kept."""
        profile = self.model_copy(deep=True)
        for name, prefix in _PREFIX.items():
            _fill(getattr(profile, name), lambda _item, p=prefix: p)
        _fill(profile.requirements, lambda item: "FR" if item.kind == "functional" else "NFR")
        return profile

    def integrity_problems(self) -> list[str]:
        """Rules that need the whole profile: unique ids, id/kind match, valid references."""
        problems: list[str] = []
        seen: dict[str, str] = {}
        collections = {name: getattr(self, name) for name in [*_PREFIX, "requirements"]}
        for name, items in collections.items():
            for item in items:
                if item.id is None:
                    problems.append(f"{name}: an item has no id")
                    continue
                if item.id in seen:
                    problems.append(f"duplicate id {item.id} in {seen[item.id]} and {name}")
                seen[item.id] = name
        for requirement in self.requirements:
            expected = "FR" if requirement.kind == "functional" else "NFR"
            if requirement.id and not requirement.id.startswith(f"{expected}-"):
                problems.append(f"{requirement.id} should be named {expected}-<n>")
        for question in self.questions:
            for ref in question.related_ids:
                if ref not in seen:
                    problems.append(f"{question.id} refers to unknown id {ref}")
        return problems

    def open_questions(self) -> list[ClarificationQuestion]:
        """Questions still waiting for an answer, most important first."""
        order = {"high": 0, "medium": 1, "low": 2}
        pending = [q for q in self.questions if q.status == "open"]
        return sorted(pending, key=lambda q: order[q.severity])


def _fill(items: list, prefix_of: Callable) -> None:
    """Give an id to every item without one, continuing each prefix's numbering."""
    highest: dict[str, int] = {}
    for item in items:
        match = _ID_PATTERN.match(item.id or "")
        if match:
            highest[match.group(1)] = max(highest.get(match.group(1), 0), int(match.group(2)))
    for item in items:
        if item.id:
            continue
        prefix = prefix_of(item)
        highest[prefix] = highest.get(prefix, 0) + 1
        item.id = f"{prefix}-{highest[prefix]}"


Severity = Literal["blocker", "major", "minor"]


class Finding(BaseModel):
    checklist_item: str
    target_id: str | None = None
    severity: Severity
    problem: Text
    suggestion: Text

    @field_validator("checklist_item")
    @classmethod
    def known_checklist_item(cls, value: str) -> str:
        if value not in CHECKLIST:
            raise ValueError(f"unknown checklist item '{value}'")
        return value


class Review(BaseModel):
    """The Critic's judgement. The verdict is computed, never trusted from the model."""

    summary: Text
    findings: list[Finding] = Field(default_factory=list)

    @property
    def verdict(self) -> Literal["accept", "revise"]:
        blocking = any(f.severity in ("blocker", "major") for f in self.findings)
        return "revise" if blocking else "accept"
