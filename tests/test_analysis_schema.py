import json

import pytest
from analysis_samples import INTRO, LIMIT_5, library_profile, library_profile_data
from pydantic import ValidationError

from agentic_pm.schemas.analysis import (
    CHECKLIST,
    ClarificationQuestion,
    Finding,
    ProjectProfile,
    Requirement,
    Review,
)


def test_a_realistic_profile_validates_and_gets_stable_ids():
    profile = library_profile()
    assert [r.id for r in profile.requirements] == [
        "FR-1",
        "FR-2",
        "FR-3",
        "FR-4",
        "FR-5",
        "NFR-1",
        "NFR-2",
    ]
    assert [g.id for g in profile.goals] == ["G-1"]
    assert [p.id for p in profile.personas] == ["P-1", "P-2"]
    assert [q.id for q in profile.questions] == ["Q-1", "Q-2", "Q-3"]
    assert profile.integrity_problems() == []


def test_assign_ids_keeps_existing_ids_and_continues_numbering():
    data = library_profile_data()
    data["requirements"][0]["id"] = "FR-7"
    profile = ProjectProfile.model_validate(data).assign_ids()
    functional = [r.id for r in profile.requirements if r.kind == "functional"]
    assert functional == ["FR-7", "FR-8", "FR-9", "FR-10", "FR-11"]


def test_assign_ids_is_idempotent():
    once = library_profile()
    assert once.assign_ids() == once


def test_profile_survives_a_json_round_trip_for_checkpointing():
    profile = library_profile()
    restored = ProjectProfile.model_validate(
        json.loads(json.dumps(profile.model_dump(mode="json")))
    )
    assert restored == profile


def test_non_functional_requirement_needs_a_category():
    with pytest.raises(ValidationError, match="category"):
        Requirement(kind="non_functional", statement="Fast.", sources=[INTRO])


def test_functional_requirement_must_not_have_a_category():
    with pytest.raises(ValidationError, match="no category"):
        Requirement(kind="functional", category="security", statement="Log in.", sources=[INTRO])


def test_every_requirement_needs_a_source():
    with pytest.raises(ValidationError):
        Requirement(kind="functional", statement="Do something.", sources=[])


def test_profile_needs_at_least_one_goal_and_requirement():
    data = library_profile_data()
    data["goals"] = []
    with pytest.raises(ValidationError):
        ProjectProfile.model_validate(data)


def test_contradiction_must_cite_both_passages():
    with pytest.raises(ValidationError, match="both passages"):
        ClarificationQuestion(
            kind="contradiction", question="Which?", why="They differ.", sources=[LIMIT_5]
        )


def test_ambiguity_must_cite_the_vague_passage():
    with pytest.raises(ValidationError, match="vague passage"):
        ClarificationQuestion(kind="ambiguity", question="What?", why="Vague.")


def test_gap_question_may_have_no_source():
    assert ClarificationQuestion(kind="gap", question="What about X?", why="Missing.")


def test_answered_question_needs_its_answer():
    with pytest.raises(ValidationError, match="answer"):
        ClarificationQuestion(kind="gap", question="Q?", why="Why.", status="answered")


def test_integrity_detects_duplicate_ids_wrong_prefix_and_unknown_references():
    profile = library_profile()
    profile.requirements[1].id = "FR-1"
    profile.requirements[5].id = "FR-9"
    profile.questions[0].related_ids = ["FR-404"]
    problems = profile.integrity_problems()
    assert any("duplicate id FR-1" in p for p in problems)
    assert any("FR-9 should be named NFR" in p for p in problems)
    assert any("unknown id FR-404" in p for p in problems)


def test_open_questions_are_ordered_by_severity_and_skip_answered_ones():
    profile = library_profile()
    profile.questions[0].status = "answered"
    profile.questions[0].answer = "5 books"
    assert [q.id for q in profile.open_questions()] == ["Q-2", "Q-3"]
    profile.questions[2].severity = "high"
    assert [q.id for q in profile.open_questions()] == ["Q-3", "Q-2"]


def finding(severity):
    return Finding(
        checklist_item="traceability", severity=severity, problem="A problem.", suggestion="Fix."
    )


@pytest.mark.parametrize(
    ("severities", "verdict"),
    [
        ([], "accept"),
        (["minor"], "accept"),
        (["minor", "major"], "revise"),
        (["blocker"], "revise"),
    ],
)
def test_verdict_is_computed_from_the_findings(severities, verdict):
    review = Review(summary="Done.", findings=[finding(s) for s in severities])
    assert review.verdict == verdict


def test_finding_must_name_a_known_checklist_item():
    with pytest.raises(ValidationError, match="unknown checklist item"):
        Finding(checklist_item="vibes", severity="minor", problem="x", suggestion="y")


def test_checklist_covers_the_reviewed_qualities():
    assert {"traceability", "no_invention", "contradiction_coverage", "question_quality"} <= set(
        CHECKLIST
    )
