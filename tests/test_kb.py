import os
import uuid
from pathlib import Path

import pytest
from fakes import HashEmbeddings

from agentic_pm.kb_store import KnowledgeStore

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")
KB_DIR = Path(__file__).resolve().parents[1] / "knowledge_base"


@pytest.fixture
def kb():
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    store = KnowledgeStore(
        DATABASE_URL, HashEmbeddings(256), dim=256, schema=f"kb_{uuid.uuid4().hex[:8]}"
    )
    store.init_schema()
    store.index_directory(KB_DIR)
    yield store
    store.drop_schema()


def test_all_documents_are_indexed(kb):
    assert set(kb.sources()) == {p.stem for p in KB_DIR.glob("*.md")}
    assert len(kb.sources()) >= 7


@pytest.mark.parametrize(
    ("question", "expected_source"),
    [
        ("INVEST independent negotiable valuable estimable small testable", "invest"),
        ("Given When Then scenario with a negative case", "acceptance_criteria"),
        ("MoSCoW priority must should could won't have", "estimation_and_prioritization"),
        (
            "detect contradictions and ambiguity, write clarification questions",
            "requirements_analysis",
        ),
        ("Definition of Ready checklist for a story", "definition_of_ready_done"),
        ("epic enabler spike as a role I want so that", "user_stories"),
        (
            "how to split a large story and make non functional requirements measurable",
            "splitting_and_nfr",
        ),
    ],
)
def test_search_finds_the_right_document(kb, question, expected_source):
    hits = kb.search(question, k=3)
    assert expected_source in [h.source for h in hits]
    assert hits[0].score >= hits[-1].score


def test_reindexing_is_idempotent(kb):
    first = kb.index_directory(KB_DIR)
    second = kb.index_directory(KB_DIR)
    assert first == second
    assert len(kb.search("story", k=50)) == first


def test_empty_directory_is_rejected(kb, tmp_path):
    with pytest.raises(ValueError, match="No Markdown files"):
        kb.index_directory(tmp_path)
