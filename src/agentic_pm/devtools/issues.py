"""Create GitHub issues from a Markdown file, skipping the ones that already exist."""

import re
from dataclasses import dataclass

import httpx

API = "https://api.github.com"
_ISSUE_TITLE = re.compile(r"^E\d+-\d+ ")


@dataclass(frozen=True)
class Issue:
    title: str
    body: str


def parse_issues(markdown: str) -> list[Issue]:
    """Each '## E<n>-<m> title' heading starts an issue; any other '## ' heading ends it."""
    issues: list[Issue] = []
    title: str | None = None
    lines: list[str] = []

    def close() -> None:
        if title is not None:
            issues.append(Issue(title, "\n".join(lines).strip()))

    for line in markdown.splitlines():
        if line.startswith("## "):
            close()
            heading = line[3:].strip()
            title = heading if _ISSUE_TITLE.match(heading) else None
            lines = []
        elif title is not None:
            lines.append(line)
    close()
    return issues


def _headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _check(response: httpx.Response) -> None:
    if response.status_code >= 400:
        message = response.json().get("message", "") if response.content else ""
        raise RuntimeError(f"GitHub answered {response.status_code}: {message}")


def existing_titles(client: httpx.Client, repo: str, token: str) -> set[str]:
    titles: set[str] = set()
    page = 1
    while True:
        response = client.get(
            f"{API}/repos/{repo}/issues",
            params={"state": "all", "per_page": 100, "page": page},
            headers=_headers(token),
        )
        _check(response)
        batch = response.json()
        titles.update(item["title"] for item in batch)
        if len(batch) < 100:
            return titles
        page += 1


def create_missing(
    client: httpx.Client, repo: str, token: str, issues: list[Issue], dry_run: bool = False
) -> list[tuple[str, str]]:
    """Return (title, outcome) for each issue: skipped, would create, or the created URL."""
    known = existing_titles(client, repo, token)
    results: list[tuple[str, str]] = []
    for issue in issues:
        if issue.title in known:
            results.append((issue.title, "already exists"))
        elif dry_run:
            results.append((issue.title, "would create"))
        else:
            response = client.post(
                f"{API}/repos/{repo}/issues",
                json={"title": issue.title, "body": issue.body},
                headers=_headers(token),
            )
            _check(response)
            results.append((issue.title, response.json()["html_url"]))
    return results
