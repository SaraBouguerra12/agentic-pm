import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def package_names(text: str) -> set[str]:
    """Normalised package names of a requirements file (extras and versions ignored)."""
    names = set()
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if not line or line.startswith("-"):
            continue
        match = re.match(r"[A-Za-z0-9][A-Za-z0-9._-]*", line)
        if match:
            names.add(re.sub(r"[-_.]+", "-", match.group(0)).lower())
    return names


def test_package_names_ignore_extras_versions_comments_and_case():
    text = "psycopg[binary]\nPyJWT\nlangfuse>=2.60,<3  # pinned\n\n# note\nlangchain_core\n"
    assert package_names(text) == {"psycopg", "pyjwt", "langfuse", "langchain-core"}


@pytest.mark.parametrize(
    ("requirements", "lock"),
    [("requirements.txt", "requirements.lock"), ("requirements-ui.txt", "requirements-ui.lock")],
)
def test_every_requirement_is_pinned_in_its_lock_file(requirements, lock):
    wanted = package_names((ROOT / requirements).read_text(encoding="utf-8"))
    pinned = package_names((ROOT / lock).read_text(encoding="utf-8"))
    missing = sorted(wanted - pinned)
    assert not missing, (
        f"{lock} is out of date, missing {missing}. Rebuild the image, then run "
        "'pip freeze' in it and save the result as the lock file."
    )
