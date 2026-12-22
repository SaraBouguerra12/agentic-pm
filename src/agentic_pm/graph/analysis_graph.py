"""Topology of the analysis graph: Analyst, Critic loop, clarification, integration.

The nodes that call models are injected, so the control flow (loop bound, human pause,
resume) is deterministic and testable without any model.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from agentic_pm.graph.state import DEFAULT_MAX_ITERATIONS, AnalysisState
from agentic_pm.schemas.analysis import ClarificationQuestion, ProjectProfile, Review

NodeFn = Callable[[AnalysisState], dict[str, Any]]


@dataclass
class AnalysisNodes:
    """The model-backed steps. Each takes the state and returns a partial state update."""

    load_spec: NodeFn
    retrieve_guidelines: NodeFn
    analyst: NodeFn
    grounding: NodeFn
    critic: NodeFn
    integrate_answers: NodeFn


def route_after_review(state: AnalysisState) -> Literal["analyst", "clarify"]:
    """Loop back to the Analyst only while the review asks for it and passes remain."""
    if state.get("review_unavailable") or not state.get("review"):
        return "clarify"
    review = Review.model_validate(state["review"])
    limit = state.get("max_iterations", DEFAULT_MAX_ITERATIONS)
    if review.verdict == "revise" and state.get("iteration", 0) < limit:
        return "analyst"
    return "clarify"


def validate_answers(
    answers: object, open_questions: list[ClarificationQuestion]
) -> dict[str, str]:
    """Keep non-blank answers to open questions; reject anything else."""
    if not isinstance(answers, dict):
        raise ValueError("answers must be an object mapping question ids to text")
    known = {q.id for q in open_questions}
    cleaned: dict[str, str] = {}
    for question_id, text in answers.items():
        if question_id not in known:
            raise ValueError(f"unknown or already answered question: {question_id}")
        if not isinstance(text, str):
            raise ValueError(f"the answer to {question_id} must be text")
        if text.strip():
            cleaned[question_id] = text.strip()
    return cleaned


def build_analysis_graph(nodes: AnalysisNodes, checkpointer: Any = None):
    def analyst(state: AnalysisState) -> dict[str, Any]:
        update = nodes.analyst(state)
        return {**update, "iteration": state.get("iteration", 0) + 1, "status": "running"}

    def clarify(state: AnalysisState) -> dict[str, Any]:
        # Everything before interrupt() runs again on resume, so it must stay side-effect free.
        profile = ProjectProfile.model_validate(state["profile"])
        open_questions = profile.open_questions()
        if not open_questions:
            return {"answers": {}}
        payload = {
            "type": "clarification",
            "questions": [q.model_dump(mode="json") for q in open_questions],
        }
        return {"answers": validate_answers(interrupt(payload), open_questions)}

    def integrate(state: AnalysisState) -> dict[str, Any]:
        if not state.get("answers"):
            return {}
        return nodes.integrate_answers(state)

    def finalize(_: AnalysisState) -> dict[str, Any]:
        return {"status": "complete"}

    graph = StateGraph(AnalysisState)
    graph.add_node("load_spec", nodes.load_spec)
    graph.add_node("retrieve_guidelines", nodes.retrieve_guidelines)
    graph.add_node("analyst", analyst)
    graph.add_node("grounding", nodes.grounding)
    graph.add_node("critic", nodes.critic)
    graph.add_node("clarify", clarify)
    graph.add_node("integrate", integrate)
    graph.add_node("finalize", finalize)

    graph.add_edge(START, "load_spec")
    graph.add_edge("load_spec", "retrieve_guidelines")
    graph.add_edge("retrieve_guidelines", "analyst")
    graph.add_edge("analyst", "grounding")
    graph.add_edge("grounding", "critic")
    graph.add_conditional_edges("critic", route_after_review, ["analyst", "clarify"])
    graph.add_edge("clarify", "integrate")
    graph.add_edge("integrate", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile(checkpointer=checkpointer)
