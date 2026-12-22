import json

import pytest
from analysis_samples import library_profile
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agentic_pm.graph.analysis_graph import (
    AnalysisNodes,
    build_analysis_graph,
    route_after_review,
    validate_answers,
)
from agentic_pm.schemas.analysis import Finding, Review


def review(*severities):
    findings = [
        Finding(
            checklist_item="traceability", severity=s, problem="A problem.", suggestion="Fix it."
        )
        for s in severities
    ]
    return Review(summary="Reviewed.", findings=findings).model_dump(mode="json")


class Recorder:
    """Stub nodes that record how often each step runs, in place of the model-backed ones."""

    def __init__(self, reviews=None, profile=None):
        self.reviews = list(reviews or [review()])
        self.profile = profile or library_profile()
        self.calls: dict[str, int] = {}
        self.integrated_with: dict | None = None

    def _count(self, name):
        self.calls[name] = self.calls.get(name, 0) + 1

    def nodes(self) -> AnalysisNodes:
        def load_spec(state):
            self._count("load_spec")
            return {"spec_chunks": [{"text": "spec"}]}

        def retrieve_guidelines(state):
            self._count("retrieve_guidelines")
            return {"guidelines": [{"source": "requirements_analysis"}]}

        def analyst(state):
            self._count("analyst")
            return {"profile": self.profile.model_dump(mode="json")}

        def grounding(state):
            self._count("grounding")
            return {"grounding": {"checked": 1, "verified": 1, "unverified": []}}

        def critic(state):
            self._count("critic")
            index = min(self.calls["critic"] - 1, len(self.reviews) - 1)
            return {"review": self.reviews[index]}

        def integrate(state):
            self._count("integrate")
            self.integrated_with = dict(state["answers"])
            profile = self.profile.model_copy(deep=True)
            for question in profile.questions:
                if question.id in state["answers"]:
                    question.status = "answered"
                    question.answer = state["answers"][question.id]
            return {"profile": profile.model_dump(mode="json")}

        return AnalysisNodes(load_spec, retrieve_guidelines, analyst, grounding, critic, integrate)


def config(thread="t1"):
    return {"configurable": {"thread_id": thread}}


def start(graph, **extra):
    return graph.invoke({"thread_id": "t1", **extra}, config())


def test_accepted_review_runs_the_analyst_once_then_pauses_for_questions():
    rec = Recorder()
    graph = build_analysis_graph(rec.nodes(), InMemorySaver())
    result = start(graph)

    assert rec.calls["analyst"] == 1
    payload = result["__interrupt__"][0].value
    assert payload["type"] == "clarification"
    assert [q["id"] for q in payload["questions"]] == ["Q-1", "Q-2", "Q-3"]
    assert graph.get_state(config()).next == ("clarify",)


def test_answers_resume_the_run_and_are_used_to_update_the_profile():
    rec = Recorder()
    graph = build_analysis_graph(rec.nodes(), InMemorySaver())
    start(graph)
    final = graph.invoke(Command(resume={"Q-1": "5 books", "Q-3": "   "}), config())

    assert rec.integrated_with == {"Q-1": "5 books"}  # blank answers are dropped
    assert final["status"] == "complete"
    questions = {q["id"]: q for q in final["profile"]["questions"]}
    assert questions["Q-1"]["status"] == "answered"
    assert questions["Q-2"]["status"] == "open"
    assert "__interrupt__" not in final


def test_reflection_loop_stops_as_soon_as_the_critic_accepts():
    rec = Recorder(reviews=[review("major"), review("blocker"), review("minor")])
    graph = build_analysis_graph(rec.nodes(), InMemorySaver())
    result = start(graph)
    assert rec.calls["analyst"] == 3
    assert rec.calls["critic"] == 3
    assert result["iteration"] == 3


def test_reflection_loop_is_bounded_even_if_the_critic_never_accepts():
    rec = Recorder(reviews=[review("blocker")])
    graph = build_analysis_graph(rec.nodes(), InMemorySaver())
    result = start(graph, max_iterations=2)
    assert rec.calls["analyst"] == 2
    assert result["iteration"] == 2
    assert "__interrupt__" in result  # the run still moves on to the user


def test_unavailable_review_does_not_block_the_run():
    rec = Recorder()
    nodes = rec.nodes()
    nodes.critic = lambda state: {"review": None, "review_unavailable": True}
    result = start(build_analysis_graph(nodes, InMemorySaver()))
    assert rec.calls["analyst"] == 1
    assert "__interrupt__" in result


def test_no_open_question_means_no_pause():
    profile = library_profile()
    profile.questions = []
    rec = Recorder(profile=profile)
    result = start(build_analysis_graph(rec.nodes(), InMemorySaver()))
    assert result["status"] == "complete"
    assert "__interrupt__" not in result
    assert "integrate" not in rec.calls


def test_a_paused_run_resumes_in_a_new_graph_instance_like_after_a_restart():
    saver = InMemorySaver()
    before = Recorder()
    start(build_analysis_graph(before.nodes(), saver))

    after = Recorder()  # a fresh process: new nodes, same persisted checkpoints
    final = build_analysis_graph(after.nodes(), saver).invoke(
        Command(resume={"Q-2": "under 2 seconds"}), config()
    )
    assert final["status"] == "complete"
    assert "analyst" not in after.calls  # nothing was recomputed
    assert after.integrated_with == {"Q-2": "under 2 seconds"}


def test_unknown_question_ids_are_rejected_on_resume():
    graph = build_analysis_graph(Recorder().nodes(), InMemorySaver())
    start(graph)
    with pytest.raises(ValueError, match="unknown or already answered"):
        graph.invoke(Command(resume={"Q-99": "whatever"}), config())


def test_threads_do_not_share_state():
    saver = InMemorySaver()
    graph = build_analysis_graph(Recorder().nodes(), saver)
    graph.invoke({"thread_id": "a"}, config("a"))
    assert graph.get_state(config("b")).values == {}
    assert graph.get_state(config("a")).next == ("clarify",)


def test_state_is_json_serialisable_so_it_can_be_checkpointed():
    graph = build_analysis_graph(Recorder().nodes(), InMemorySaver())
    start(graph)
    json.dumps(graph.get_state(config()).values)


@pytest.mark.parametrize(
    ("verdict_findings", "iteration", "expected"),
    [
        (["major"], 1, "analyst"),
        (["major"], 3, "clarify"),
        ([], 1, "clarify"),
        (["minor"], 1, "clarify"),
    ],
)
def test_routing_rule(verdict_findings, iteration, expected):
    state = {"review": review(*verdict_findings), "iteration": iteration, "max_iterations": 3}
    assert route_after_review(state) == expected


def test_validate_answers_rules():
    questions = library_profile().open_questions()
    assert validate_answers({"Q-1": " yes "}, questions) == {"Q-1": "yes"}
    assert validate_answers({}, questions) == {}
    with pytest.raises(ValueError, match="mapping"):
        validate_answers(["Q-1"], questions)
    with pytest.raises(ValueError, match="must be text"):
        validate_answers({"Q-1": 5}, questions)
