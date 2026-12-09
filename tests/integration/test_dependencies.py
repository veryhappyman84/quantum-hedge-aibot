"""Reproducible dependencies (ST00-013)."""

import re
import tomllib
from pathlib import Path
from typing import Any

import pytest

STAGE_00_RUNTIME = {"pydantic", "pydantic-settings", "pyyaml"}
STAGE_00_DEV = {"pytest", "pytest-cov", "hypothesis", "ruff", "mypy", "types-pyyaml"}
DEFERRED_TO_LATER_STAGES = {
    "numpy",
    "scipy",
    "pandas",
    "polars",
    "statsmodels",
    "scikit-learn",
    "cvxpy",
    "duckdb",
    "pyarrow",
    "fastapi",
    "uvicorn",
    "plotly",
}


def _name(requirement: str) -> str:
    match = re.match(r"^[A-Za-z0-9_.\-]+", requirement)
    assert match is not None
    return match.group(0).lower().replace("_", "-")


@pytest.fixture(scope="module")
def pyproject(repo_root: Path) -> dict[str, Any]:
    return tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def lock(repo_root: Path) -> dict[str, Any]:
    return tomllib.loads((repo_root / "uv.lock").read_text(encoding="utf-8"))


@pytest.mark.acceptance("ST00-013")
def test_python_312_pinned(pyproject: dict[str, Any], repo_root: Path) -> None:
    assert pyproject["project"]["requires-python"] == ">=3.12,<3.13"
    assert (repo_root / ".python-version").read_text(encoding="utf-8").strip() == "3.12"


@pytest.mark.acceptance("ST00-013")
def test_declared_dependencies_match_stage_00(pyproject: dict[str, Any]) -> None:
    runtime = {_name(r) for r in pyproject["project"]["dependencies"]}
    dev = {_name(r) for r in pyproject["dependency-groups"]["dev"]}
    assert runtime == STAGE_00_RUNTIME
    assert dev == STAGE_00_DEV


@pytest.mark.acceptance("ST00-013")
def test_lockfile_pins_every_dependency(lock: dict[str, Any], pyproject: dict[str, Any]) -> None:
    assert pyproject["project"]["requires-python"] == ">=3.12,<3.13"
    assert lock["requires-python"] in {">=3.12,<3.13", "==3.12.*"}
    locked = {p["name"]: p for p in lock["package"]}
    for name in STAGE_00_RUNTIME | STAGE_00_DEV:
        assert name in locked, f"{name} missing from uv.lock"
        package = locked[name]
        assert re.fullmatch(r"\d+(\.\d+)*([a-z0-9.+-]*)", package["version"])
        artifacts = package.get("wheels", []) + ([package["sdist"]] if "sdist" in package else [])
        assert artifacts, f"{name} has no pinned artifacts"
        assert all(a["hash"].startswith("sha256:") for a in artifacts)


def test_later_stage_libraries_not_installed_early(lock: dict[str, Any]) -> None:
    locked = {p["name"] for p in lock["package"]}
    assert not (locked & DEFERRED_TO_LATER_STAGES)
