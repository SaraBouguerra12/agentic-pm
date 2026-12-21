"""Deterministic traceability check: does every cited quote really appear in the specification?

This does not depend on any model, so it also measures hallucination in the evaluation.
"""

import re
import unicodedata

from pydantic import BaseModel

from agentic_pm.ingestion.models import Chunk
from agentic_pm.schemas.analysis import ProjectProfile, SourceRef

_ELLIPSIS = re.compile(r"\.\.\.|\u2026")
_MARKUP = re.compile(r"[*_`#>|]")


def normalise(text: str) -> str:
    """Make quotes comparable: unify quotes and dashes, drop markdown, collapse spaces."""
    text = unicodedata.normalize("NFKC", text)
    for old, new in {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"'}.items():
        text = text.replace(old, new)
    text = text.replace("\u2013", "-").replace("\u2014", "-")
    text = _MARKUP.sub(" ", text)
    return re.sub(r"\s+", " ", text).strip().lower()


class UnverifiedRef(BaseModel):
    item_id: str
    section: str | None
    quote: str
    reason: str


class GroundingReport(BaseModel):
    checked: int
    verified: int
    unverified: list[UnverifiedRef]

    @property
    def rate(self) -> float:
        return self.verified / self.checked if self.checked else 1.0


def _quote_found(quote: str, haystack: str) -> bool:
    """A quote matches when all its fragments (split on ellipses) appear, in order."""
    position = 0
    for fragment in _ELLIPSIS.split(quote):
        fragment = normalise(fragment)
        if len(fragment) < 3:
            continue
        found = haystack.find(fragment, position)
        if found < 0:
            return False
        position = found + len(fragment)
    return True


def _refs(profile: ProjectProfile) -> list[tuple[str, SourceRef]]:
    found: list[tuple[str, SourceRef]] = []
    for name in ("goals", "personas", "requirements", "constraints", "out_of_scope", "questions"):
        for item in getattr(profile, name):
            for ref in item.sources:
                found.append((item.id or name, ref))
    return found


def verify_sources(profile: ProjectProfile, chunks: list[Chunk]) -> GroundingReport:
    """Check every source quote against the specification, and its section when given."""
    whole = normalise("\n".join(chunk.text for chunk in chunks))
    by_section: dict[str, str] = {}
    for chunk in chunks:
        if chunk.section_number:
            by_section[chunk.section_number] = (
                by_section.get(chunk.section_number, "") + " " + normalise(chunk.text)
            )

    unverified: list[UnverifiedRef] = []
    references = _refs(profile)
    for item_id, ref in references:
        if ref.section and ref.section in by_section:
            ok, reason = _quote_found(ref.quote, by_section[ref.section]), "quote not in section"
        elif ref.section:
            ok, reason = False, "section does not exist"
        else:
            ok, reason = _quote_found(ref.quote, whole), "quote not in specification"
        if not ok:
            unverified.append(
                UnverifiedRef(item_id=item_id, section=ref.section, quote=ref.quote, reason=reason)
            )
    return GroundingReport(
        checked=len(references), verified=len(references) - len(unverified), unverified=unverified
    )
