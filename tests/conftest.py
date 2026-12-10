"""Shared fixtures. All test data is synthetic or derived from the shipped config."""

import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml

from quantum_hedge.configuration.loader import ConfigBundle, load_config_bundle
from quantum_hedge.configuration.yaml_loader import load_yaml_file

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = REPO_ROOT / "config"
SYNTHETIC_FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "synthetic"

ConfigEditor = Callable[[str, Callable[[dict[str, Any]], None]], None]


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


@pytest.fixture(scope="session")
def config_dir() -> Path:
    return CONFIG_DIR


@pytest.fixture(scope="session")
def bundle() -> ConfigBundle:
    return load_config_bundle(CONFIG_DIR)


@pytest.fixture
def config_copy(tmp_path: Path) -> Path:
    """A writable copy of the shipped configuration directory."""
    target = tmp_path / "config"
    shutil.copytree(CONFIG_DIR, target)
    return target


@pytest.fixture
def edit_config(config_copy: Path) -> ConfigEditor:
    """Return a function that mutates one YAML file in ``config_copy`` in place."""

    def _edit(relative: str, mutate: Callable[[dict[str, Any]], None]) -> None:
        path = config_copy / relative
        data = load_yaml_file(path)
        mutate(data)
        path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    return _edit


@pytest.fixture
def load_raw() -> Callable[[str], dict[str, Any]]:
    """Return a loader for a fresh, mutable copy of a shipped YAML document."""

    def _load(relative: str) -> dict[str, Any]:
        return load_yaml_file(CONFIG_DIR / relative)

    return _load


@pytest.fixture(scope="session")
def synthetic_fixture_dir() -> Path:
    return SYNTHETIC_FIXTURE_DIR
