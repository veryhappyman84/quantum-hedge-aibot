"""OI-022: Dependabot opens update PRs only; nothing merges automatically."""

from pathlib import Path
from typing import Any

import pytest
import yaml


@pytest.fixture(scope="module")
def dependabot(repo_root: Path) -> dict[str, Any]:
    data = yaml.safe_load((repo_root / ".github" / "dependabot.yml").read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_version_and_ecosystems(dependabot: dict[str, Any]) -> None:
    assert dependabot["version"] == 2
    ecosystems = {(u["package-ecosystem"], u["directory"]) for u in dependabot["updates"]}
    assert ecosystems == {("github-actions", "/"), ("docker", "/"), ("uv", "/"), ("pip", "/docker")}


@pytest.mark.parametrize("index", range(4))
def test_each_update_targets_main_with_limits(dependabot: dict[str, Any], index: int) -> None:
    update = dependabot["updates"][index]
    assert update["target-branch"] == "main"
    assert update["schedule"]["interval"] in {"daily", "weekly", "monthly"}
    assert 0 < update["open-pull-requests-limit"] <= 5
    assert "dependencies" in update["labels"]


def test_no_automerge_anywhere(repo_root: Path) -> None:
    github = repo_root / ".github"
    texts = [p.read_text(encoding="utf-8").lower() for p in github.rglob("*.y*ml")]
    for text in texts:
        for forbidden in (
            "automerge",
            "auto-merge",
            "gh pr merge",
            "enable-pull-request-automerge",
        ):
            assert forbidden not in text, forbidden


def test_dependency_prs_run_full_ci(repo_root: Path) -> None:
    workflow = yaml.safe_load(
        (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    )
    triggers = workflow.get("on", workflow.get(True))
    assert "pull_request" in triggers
    assert set(workflow["jobs"]) == {"quality", "security-scan", "docker"}
    assert workflow["permissions"] == {"contents": "read"}


def test_dockerfile_compatible_with_dependabot(repo_root: Path) -> None:
    dockerfile = (repo_root / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM ${" not in dockerfile
