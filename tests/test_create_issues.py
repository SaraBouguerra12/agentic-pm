import json
from pathlib import Path

import httpx
import pytest

from agentic_pm.devtools.issues import Issue, create_missing, parse_issues

ISSUES_FILE = Path(__file__).resolve().parents[1] / "docs" / "sprint3_issues.md"
TOKEN = "github_pat_SECRET_VALUE"

SAMPLE = """# Title

Preamble that belongs to no issue.

## E1-1 First issue

Body one.

### Acceptance criteria

text

## E1-2 Second issue (REQ-1)

Body two.

## Not planned

Ignored section.
"""


def test_parse_splits_on_issue_headings_only():
    issues = parse_issues(SAMPLE)
    assert [i.title for i in issues] == ["E1-1 First issue", "E1-2 Second issue (REQ-1)"]
    assert "### Acceptance criteria" in issues[0].body
    assert "Body two." not in issues[0].body
    assert "Ignored section" not in issues[1].body


def test_the_sprint_3_file_yields_the_six_planned_stories():
    issues = parse_issues(ISSUES_FILE.read_text(encoding="utf-8"))
    assert [i.title.split(" ")[0] for i in issues] == [
        "E3-1",
        "E3-2",
        "E3-3",
        "E3-4",
        "E3-5",
        "E3-7",
    ]
    for issue in issues:
        assert "Scenario:" in issue.body
        assert "**Estimate.**" in issue.body
        assert "```gherkin" in issue.body


def github(existing, created):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == f"Bearer {TOKEN}"
        if request.method == "GET":
            page = int(request.url.params["page"])
            batch = existing[(page - 1) * 100 : page * 100]
            return httpx.Response(200, json=[{"title": t} for t in batch])
        payload = json.loads(request.content)
        created.append(payload)
        return httpx.Response(
            201, json={"html_url": f"https://github.com/o/r/issues/{len(created)}"}
        )

    return httpx.Client(transport=httpx.MockTransport(handler))


ISSUES = [Issue("E1-1 First", "body 1"), Issue("E1-2 Second", "body 2")]


def test_only_missing_issues_are_created():
    created: list = []
    results = create_missing(github(["E1-1 First"], created), "o/r", TOKEN, ISSUES)
    assert results[0] == ("E1-1 First", "already exists")
    assert results[1] == ("E1-2 Second", "https://github.com/o/r/issues/1")
    assert created == [{"title": "E1-2 Second", "body": "body 2"}]


def test_running_twice_creates_nothing_the_second_time():
    created: list = []
    create_missing(github([], created), "o/r", TOKEN, ISSUES)
    created.clear()
    create_missing(github([i.title for i in ISSUES], created), "o/r", TOKEN, ISSUES)
    assert created == []


def test_dry_run_creates_nothing():
    created: list = []
    results = create_missing(github([], created), "o/r", TOKEN, ISSUES, dry_run=True)
    assert [outcome for _, outcome in results] == ["would create", "would create"]
    assert created == []


def test_existing_issues_are_found_across_pages():
    many = [f"old issue {n}" for n in range(150)] + ["E1-1 First"]
    created: list = []
    results = create_missing(github(many, created), "o/r", TOKEN, ISSUES)
    assert results[0][1] == "already exists"


def test_api_errors_are_readable_and_never_contain_the_token():
    def refuse(request):
        return httpx.Response(401, json={"message": "Bad credentials"})

    client = httpx.Client(transport=httpx.MockTransport(refuse))
    with pytest.raises(RuntimeError) as error:
        create_missing(client, "o/r", TOKEN, ISSUES)
    assert "401" in str(error.value)
    assert "Bad credentials" in str(error.value)
    assert TOKEN not in str(error.value)
