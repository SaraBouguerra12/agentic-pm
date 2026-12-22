"""Create the issues listed in a Markdown file (default: docs/sprint3_issues.md).

Needs GITHUB_TOKEN (fine-grained token with Issues read/write on the repository) and
GITHUB_REPO (owner/name) in the environment. Use --dry-run to preview.
"""

import os
import sys
from pathlib import Path

import httpx

from agentic_pm.devtools.issues import create_missing, parse_issues


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry_run = "--dry-run" in sys.argv
    path = Path(args[0] if args else "docs/sprint3_issues.md")
    token, repo = os.environ.get("GITHUB_TOKEN", ""), os.environ.get("GITHUB_REPO", "")
    if not token or not repo:
        sys.exit("Set GITHUB_TOKEN and GITHUB_REPO (owner/name) in .env first.")

    issues = parse_issues(path.read_text(encoding="utf-8"))
    print(f"{len(issues)} issues found in {path}")
    with httpx.Client(timeout=30) as client:
        for title, outcome in create_missing(client, repo, token, issues, dry_run=dry_run):
            print(f"- {title}: {outcome}")


if __name__ == "__main__":
    main()
