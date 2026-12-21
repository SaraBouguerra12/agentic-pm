"""State of the analysis graph.

Everything is stored as plain JSON-compatible data (dicts, lists, strings) so that the
checkpointer can persist it and a run can resume after a restart. Pydantic models are
re-validated from these dicts when a node needs them.
"""

from typing import Literal, TypedDict

DEFAULT_MAX_ITERATIONS = 3

Status = Literal["running", "complete", "failed"]


class AnalysisState(TypedDict, total=False):
    thread_id: str
    spec_chunks: list[dict]  # the specification, section-aware chunks in document order
    guidelines: list[dict]  # Scrum guideline excerpts retrieved from the knowledge base
    profile: dict | None  # ProjectProfile as JSON
    grounding: dict | None  # GroundingReport as JSON
    review: dict | None  # Review as JSON
    review_unavailable: bool  # the Critic could not produce a valid review
    iteration: int  # number of Analyst passes done so far
    max_iterations: int  # hard stop for the reflection loop
    answers: dict[str, str]  # question id -> the user's answer
    status: Status
    errors: list[str]
