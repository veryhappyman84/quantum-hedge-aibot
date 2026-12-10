"""Supply-chain pinning regression tests (AUD-007, AUD-009, AUD-010, AUD-011)."""

import re
import tomllib
from pathlib import Path

import pytest

SHA40 = re.compile(r"^[0-9a-f]{40}$")


def _workflow_files(repo_root: Path) -> list[Path]:
    return sorted((repo_root / ".github" / "workflows").glob("*.y*ml"))


def test_workflows_exist(repo_root: Path) -> None:
    assert _workflow_files(repo_root)


def test_every_action_pinned_to_full_commit_sha(repo_root: Path) -> None:
    """AUD-007: tags are mutable; only full 40-character commit SHAs are accepted."""
    offenders: list[str] = []
    for path in _workflow_files(repo_root):
        for line in path.read_text(encoding="utf-8").splitlines():
            match = re.search(r"uses:\s*([^\s#]+)", line)
            if not match:
                continue
            ref = match.group(1)
            if ref.startswith("./"):
                continue
            _, _, version = ref.partition("@")
            if not SHA40.match(version) or "#" not in line:
                offenders.append(f"{path.name}: {line.strip()}")
    assert offenders == []


def test_build_backend_exactly_pinned(repo_root: Path) -> None:
    """AUD-009: build requirements and their transitive build deps are exact pins."""
    pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    requires = pyproject["build-system"]["requires"]
    assert requires
    assert all("==" in r for r in requires)
    constraints = pyproject["tool"]["uv"]["build-constraint-dependencies"]
    names = {c.split("==")[0] for c in constraints}
    assert all("==" in c for c in constraints)
    assert {"hatchling", "packaging", "pathspec", "pluggy", "trove-classifiers"} <= names
    assert pyproject["tool"]["uv"]["required-version"].startswith("==")


def test_docker_uv_bootstrap_hash_pinned(repo_root: Path) -> None:
    dockerfile = (repo_root / "Dockerfile").read_text(encoding="utf-8")
    assert "--require-hashes" in dockerfile
    requirements = (repo_root / "docker" / "uv-requirements.txt").read_text(encoding="utf-8")
    assert re.search(r"^uv==\d+\.\d+\.\d+", requirements, re.MULTILINE)
    assert len(re.findall(r"--hash=sha256:[0-9a-f]{64}", requirements)) >= 1


def test_uv_version_consistent(repo_root: Path) -> None:
    pyproject = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    required = pyproject["tool"]["uv"]["required-version"].removeprefix("==")
    workflow = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    requirements = (repo_root / "docker" / "uv-requirements.txt").read_text(encoding="utf-8")
    assert f'UV_VERSION: "{required}"' in workflow
    assert f"uv=={required}" in requirements


@pytest.mark.parametrize(
    "pattern",
    [
        r'GITLEAKS_VERSION: "\d+\.\d+\.\d+"',
        r'GITLEAKS_SHA256: "[0-9a-f]{64}"',
        r"sha256sum --check --strict",
        r"gitleaks\" git --redact",
        r"gitleaks\" dir --redact",
        r"fetch-depth: 0",
        r'PIP_AUDIT_VERSION: "\d+\.\d+\.\d+"',
        r"--all-groups",
        r"--require-hashes --disable-pip --strict",
    ],
)
def test_security_scanners_configured(repo_root: Path, pattern: str) -> None:
    """AUD-010/011: pinned scanners, checksum verification, full history, redaction."""
    workflow = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert re.search(pattern, workflow)


def test_no_scanner_result_suppression(repo_root: Path) -> None:
    workflow = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    for forbidden in ("--ignore-vuln", "continue-on-error: true", "|| true", "--exit-code 0"):
        assert forbidden not in workflow


def test_docker_base_image_pinned_by_digest(repo_root: Path) -> None:
    """AUD-008: every base image reference carries an immutable sha256 digest.

    Since Stage 00.2 the reference is written literally on each FROM line (Dependabot
    cannot update ARG defaults); all stages must use the identical pinned reference.
    """
    dockerfile = (repo_root / "Dockerfile").read_text(encoding="utf-8")
    refs = [line.split()[1] for line in dockerfile.splitlines() if line.startswith("FROM ")]
    assert len(refs) >= 2
    for ref in refs:
        assert re.fullmatch(r"python:3\.12-slim-bookworm@sha256:[0-9a-f]{64}", ref), ref
    assert len(set(refs)) == 1
    assert "${" not in "".join(refs)


def test_temporary_digest_step_removed(repo_root: Path) -> None:
    workflow = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "TEMPORARY" not in workflow
    assert "imagetools inspect" not in workflow
