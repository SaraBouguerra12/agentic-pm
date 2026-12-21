"""A realistic analysis of eval/specs/01_library.md, shared by the analysis tests."""

from pathlib import Path

from agentic_pm.ingestion import ingest_file
from agentic_pm.schemas.analysis import ProjectProfile

SPEC_PATH = Path(__file__).resolve().parents[1] / "eval" / "specs" / "01_library.md"


def library_chunks():
    return ingest_file(SPEC_PATH)


def ref(section, heading, quote):
    return {"section": section, "heading": heading, "quote": quote}


INTRO = ref("1", "1. Introduction", "A city library wants a web application")
USERS = ref("1", "1. Introduction", "The users are librarians and library members.")
LIMIT_5 = ref("2.2", "2.2 Loans", "Members can borrow up to 5 books at the same time")
LIMIT_3 = ref("4", "4. Business rules", "A member can have at most 3 loans at a time")


def library_profile_data() -> dict:
    return {
        "project_name": "Library Management System",
        "summary": "A web application for a city library to manage its catalogue and loans.",
        "language": "en",
        "goals": [
            {
                "statement": "Manage the library catalogue and book loans in a web application.",
                "sources": [INTRO],
            }
        ],
        "personas": [
            {"name": "Librarian", "description": "Manages books and loans.", "sources": [USERS]},
            {"name": "Member", "description": "Borrows and searches books.", "sources": [USERS]},
        ],
        "requirements": [
            {
                "kind": "functional",
                "statement": "Librarians can add, edit and remove books.",
                "actor": "Librarian",
                "sources": [
                    ref("2.1", "2.1 Catalogue", "Librarians can add, edit and remove books")
                ],
            },
            {
                "kind": "functional",
                "statement": "Members can borrow up to 5 books at the same time.",
                "actor": "Member",
                "sources": [LIMIT_5],
            },
            {
                "kind": "functional",
                "statement": "A loan lasts 21 days.",
                "sources": [ref("2.2", "2.2 Loans", "A loan lasts 21 days")],
            },
            {
                "kind": "functional",
                "statement": "Librarians can register returns and see overdue loans.",
                "actor": "Librarian",
                "sources": [ref("2.2", "2.2 Loans", "Librarians can register returns")],
            },
            {
                "kind": "functional",
                "statement": "Members can search the catalogue by title or author.",
                "actor": "Member",
                "sources": [
                    ref("2.3", "2.3 Search", "Members can search the catalogue by title or author")
                ],
            },
            {
                "kind": "non_functional",
                "category": "performance",
                "statement": "The system must be fast.",
                "sources": [ref("3", "3. Non-functional requirements", "The system must be fast")],
            },
            {
                "kind": "non_functional",
                "category": "privacy",
                "statement": "Member data must be protected.",
                "sources": [
                    ref("3", "3. Non-functional requirements", "Member data must be protected")
                ],
            },
        ],
        "out_of_scope": [
            {
                "statement": "Payment of fines and a mobile application.",
                "sources": [
                    ref("5", "5. Out of scope", "Payment of fines and a mobile application")
                ],
            }
        ],
        "questions": [
            {
                "kind": "contradiction",
                "question": "How many books can a member borrow: 5 books or 3 loans?",
                "why": "Sections 2.2 and 4 give different limits.",
                "severity": "high",
                "sources": [LIMIT_5, LIMIT_3],
                "options": ["5 books", "3 books"],
                "related_ids": ["FR-2"],
            },
            {
                "kind": "ambiguity",
                "question": "What response time is acceptable for the system to be fast?",
                "why": "'Fast' cannot be tested without a measurable target.",
                "severity": "medium",
                "sources": [ref("3", "3. Non-functional requirements", "The system must be fast")],
                "related_ids": ["NFR-1"],
            },
            {
                "kind": "gap",
                "question": "What is the amount or rule of the fine for a late return?",
                "why": "The specification mentions a fine but never defines it.",
                "severity": "low",
                "sources": [ref("4", "4. Business rules", "Late returns are subject to a fine")],
            },
        ],
    }


def library_profile() -> ProjectProfile:
    return ProjectProfile.model_validate(library_profile_data()).assign_ids()
