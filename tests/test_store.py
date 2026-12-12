import os
import uuid

import pytest
from fakes import HashEmbeddings

from agentic_pm.ingestion.chunker import split_markdown
from agentic_pm.rag_store import ProjectNotFoundError, SpecStore

DATABASE_URL = os.environ.get("TEST_DATABASE_URL")

LIBRARY = """# Library

## 2.1 Catalogue

Librarians can add, edit and remove books with a title, an author and an ISBN.

## 2.2 Loans

Members can borrow up to five books at the same time for twenty one days.

## 2.3 Search

Members can search the catalogue by title or author.
"""

HOSPITAL = """# Hospital

## 1. Appointments

Patients can book an appointment with a doctor and receive a reminder by email.
"""


@pytest.fixture
def store():
    if not DATABASE_URL:
        pytest.skip("TEST_DATABASE_URL is not set")
    instance = SpecStore(
        DATABASE_URL, HashEmbeddings(256), dim=256, schema=f"t_{uuid.uuid4().hex[:8]}"
    )
    instance.init_schema()
    yield instance
    instance.drop_schema()


def test_search_returns_the_relevant_section(store):
    project = store.get_or_create_project("alice", "library")
    store.add_document("alice", project, "library.md", split_markdown(LIBRARY))
    hits = store.search("alice", project, "how many books can a member borrow", k=3)
    assert hits[0].section_number == "2.2"
    assert hits[0].filename == "library.md"
    assert hits[0].score >= hits[-1].score


def test_other_user_cannot_search_a_project(store):
    project = store.get_or_create_project("alice", "library")
    store.add_document("alice", project, "library.md", split_markdown(LIBRARY))
    with pytest.raises(ProjectNotFoundError):
        store.search("bob", project, "books")


def test_other_user_cannot_add_to_a_project(store):
    project = store.get_or_create_project("alice", "library")
    with pytest.raises(ProjectNotFoundError):
        store.add_document("bob", project, "x.md", split_markdown(LIBRARY))


def test_other_user_cannot_delete_a_project(store):
    project = store.get_or_create_project("alice", "library")
    with pytest.raises(ProjectNotFoundError):
        store.delete_project("bob", project)


def test_search_is_scoped_to_one_project(store):
    library = store.get_or_create_project("alice", "library")
    hospital = store.get_or_create_project("alice", "hospital")
    store.add_document("alice", library, "library.md", split_markdown(LIBRARY))
    store.add_document("alice", hospital, "hospital.md", split_markdown(HOSPITAL))
    hits = store.search("alice", hospital, "appointment doctor", k=10)
    assert {h.filename for h in hits} == {"hospital.md"}


def test_reindexing_the_same_file_replaces_it(store):
    project = store.get_or_create_project("alice", "library")
    chunks = split_markdown(LIBRARY)
    store.add_document("alice", project, "library.md", chunks)
    store.add_document("alice", project, "library.md", chunks)
    assert store.count_chunks("alice", project) == len(chunks)


def test_project_is_reused_for_the_same_owner_and_name(store):
    assert store.get_or_create_project("alice", "p") == store.get_or_create_project("alice", "p")


def test_deleting_a_project_removes_its_chunks(store):
    project = store.get_or_create_project("alice", "library")
    store.add_document("alice", project, "library.md", split_markdown(LIBRARY))
    store.delete_project("alice", project)
    with pytest.raises(ProjectNotFoundError):
        store.count_chunks("alice", project)


def test_wrong_embedding_dimension_is_rejected(store):
    wrong = SpecStore(DATABASE_URL, HashEmbeddings(32), dim=256, schema=store._schema)
    project = wrong.get_or_create_project("alice", "library")
    with pytest.raises(ValueError, match="dimensions"):
        wrong.add_document("alice", project, "x.md", split_markdown(LIBRARY))
