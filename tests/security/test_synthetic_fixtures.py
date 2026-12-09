"""ST00-010: every test fixture is explicitly labelled synthetic; none can reach research."""

import json
from pathlib import Path

import pytest

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.settings import load_runtime_settings
from quantum_hedge.core.errors import SyntheticDataViolationError
from quantum_hedge.core.provenance import (
    DatasetProvenance,
    authorize_dataset_use,
    canonical_json_bytes,
    verify_dataset_bytes,
)


def _fixture_files(fixture_root: Path) -> list[Path]:
    return sorted(p for p in fixture_root.rglob("*") if p.is_file() and p.name != "README.md")


@pytest.mark.acceptance("ST00-010")
def test_all_fixtures_are_synthetic(repo_root: Path) -> None:
    fixture_root = repo_root / "tests" / "fixtures"
    files = _fixture_files(fixture_root)
    assert files, "expected at least one synthetic fixture"
    for path in files:
        assert path.parent.name == "synthetic", f"{path} outside fixtures/synthetic"
        assert path.name.startswith("synthetic_"), f"{path} is not named synthetic_*"
        document = json.loads(path.read_text(encoding="utf-8"))
        provenance = DatasetProvenance.model_validate_json(json.dumps(document["provenance"]))
        assert provenance.data_type == "SYNTHETIC_FIXTURE"
        verify_dataset_bytes(provenance, canonical_json_bytes(document["data"]))


@pytest.mark.acceptance("ST00-010")
def test_fixtures_cannot_be_authorised_for_research(
    synthetic_fixture_dir: Path, bundle: ConfigBundle
) -> None:
    for path in _fixture_files(synthetic_fixture_dir):
        document = json.loads(path.read_text(encoding="utf-8"))
        provenance = DatasetProvenance.model_validate_json(json.dumps(document["provenance"]))
        payload = canonical_json_bytes(document["data"])
        test_runtime = load_runtime_settings({"QH_ENVIRONMENT": "test"})
        authorize_dataset_use(provenance, payload, runtime=test_runtime, policy=bundle.system.data)
        for environment in ("development", "ci", "container"):
            runtime = load_runtime_settings({"QH_ENVIRONMENT": environment})
            with pytest.raises(SyntheticDataViolationError):
                authorize_dataset_use(
                    provenance, payload, runtime=runtime, policy=bundle.system.data
                )


def test_data_directory_holds_no_fixtures(repo_root: Path) -> None:
    data_files = [
        p.name for p in (repo_root / "data").rglob("*") if p.is_file() and p.name != "README.md"
    ]
    assert data_files == []
