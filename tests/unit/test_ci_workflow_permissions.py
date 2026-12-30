"""A job that installs packages or builds code has no write permission.

A bad npm or pip package runs its code during the install or the build. If that job
also has a token that can write, the package can push code, change a release or post
as the repository. So each workflow builds in a job with read permission only, and a
second job, which installs nothing and runs no build, does the write step.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import yaml

_WORKFLOWS = Path(__file__).resolve().parents[2] / ".github" / "workflows"

# A step that runs one of these installs packages or runs project code that a
# package can change.
_INSTALL_OR_BUILD = re.compile(
    r"\b(npm (ci|install|run|exec)|npx|pip3? install|uv (pip|sync|run)|pytest"
    r"|bash ci/(build|setup|e2e|test)[\w-]*\.sh|playwright|vitest|stryker|mutmut)\b"
)
_SETUP_ACTIONS = ("actions/setup-node@", "actions/setup-python@")


def _workflows() -> list[Path]:
    return sorted(_WORKFLOWS.glob("*.yml"))


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _writes(permissions: object) -> list[str]:
    """Return the scopes that a ``permissions`` value lets the token write."""
    if permissions == "write-all":
        return ["all"]
    if isinstance(permissions, dict):
        return sorted(k for k, v in permissions.items() if v == "write")
    return []


def _builds(job: dict) -> list[str]:
    """Return the steps of a job that install packages or build code."""
    found = []
    for step in job.get("steps", []):
        name = step.get("name") or step.get("uses") or step.get("run", "")[:40]
        sets_up = str(step.get("uses", "")).startswith(_SETUP_ACTIONS)
        if sets_up or _INSTALL_OR_BUILD.search(step.get("run", "")):
            found.append(name)
    return found


@pytest.mark.parametrize("path", _workflows(), ids=lambda p: p.name)
def test_no_workflow_gives_write_permission_to_all_its_jobs(path: Path) -> None:
    assert _writes(_load(path).get("permissions")) == [], (
        f"{path.name}: set write permissions on the job that needs them"
    )


@pytest.mark.parametrize("path", _workflows(), ids=lambda p: p.name)
def test_no_job_that_builds_can_write(path: Path) -> None:
    for name, job in _load(path)["jobs"].items():
        writes = _writes(job.get("permissions"))
        builds = _builds(job)
        assert not (writes and builds), (
            f"{path.name} job {name!r} can write {writes} and runs {builds}. "
            "Build in a read-only job, and pass the result as an artifact."
        )


def test_the_check_finds_a_build_in_a_job_that_can_write() -> None:
    job = {
        "permissions": {"contents": "write", "issues": "read"},
        "steps": [
            {"run": "npm ci --prefix frontend"},
            {"uses": "actions/setup-python@v7"},
        ],
    }
    assert _writes(job["permissions"]) == ["contents"]
    assert _builds(job) == ["npm ci --prefix frontend", "actions/setup-python@v7"]
    assert _writes("write-all") == ["all"]
    assert _writes("read-all") == []
    assert _builds({"steps": [{"run": "python3 ci/release-issues.py --json"}]}) == []


def test_local_vale_is_the_version_that_ci_uses() -> None:
    root = _WORKFLOWS.parents[1]
    script = (root / "ci" / "setup-ci-deps.sh").read_text(encoding="utf-8")
    local = re.search(r'VALE_VERSION="\$\{VALE_VERSION:-([\d.]+)\}"', script)
    steps = _load(_WORKFLOWS / "lint.yml")["jobs"]["vale"]["steps"]
    action = next(s for s in steps if "vale-action@" in s.get("uses", ""))
    assert local is not None
    assert str(action["with"]["version"]) == local.group(1)
