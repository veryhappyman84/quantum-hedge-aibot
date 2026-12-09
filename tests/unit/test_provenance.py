"""Synthetic data isolation (ST00-010)."""

import hashlib
import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.core.errors import SyntheticDataViolationError
from quantum_hedge.core.provenance import DatasetProvenance, authorize_dataset_use

HASH = "a" * 64


def _provenance(**overrides: Any) -> DatasetProvenance:
    fields: dict[str, Any] = {
        "data_type": "SYNTHETIC_FIXTURE",
        "source": "unit test",
        "dataset_id": "synthetic_unit",
        "dataset_hash": HASH,
        "created_utc": datetime(2026, 1, 1, tzinfo=UTC),
        "label": "SYNTHETIC_FIXTURE - tests only",
    }
    fields.update(overrides)
    return DatasetProvenance(**fields)


class _Policy:
    def __init__(self, *, fixtures: bool, production: bool) -> None:
        self.allow_synthetic_test_fixtures = fixtures
        self.allow_synthetic_production_data = production


@pytest.mark.acceptance("ST00-010")
def test_synthetic_allowed_in_test_context(bundle: ConfigBundle) -> None:
    authorize_dataset_use(_provenance(), context="TEST", policy=bundle.system.data)


@pytest.mark.acceptance("ST00-010")
def test_synthetic_rejected_in_research_context(bundle: ConfigBundle) -> None:
    with pytest.raises(SyntheticDataViolationError, match="RESEARCH run"):
        authorize_dataset_use(_provenance(), context="RESEARCH", policy=bundle.system.data)


@pytest.mark.acceptance("ST00-010")
def test_synthetic_rejected_when_fixtures_disabled() -> None:
    with pytest.raises(SyntheticDataViolationError, match="disabled"):
        authorize_dataset_use(
            _provenance(), context="TEST", policy=_Policy(fixtures=False, production=False)
        )


def test_synthetic_rejected_if_policy_is_tampered() -> None:
    with pytest.raises(SyntheticDataViolationError, match="production"):
        authorize_dataset_use(
            _provenance(), context="TEST", policy=_Policy(fixtures=True, production=True)
        )


def test_provider_data_allowed_in_research(bundle: ConfigBundle) -> None:
    provider = _provenance(data_type="PROVIDER_DATA", label="vendor daily bars")
    authorize_dataset_use(provider, context="RESEARCH", policy=bundle.system.data)


@pytest.mark.acceptance("ST00-010")
def test_synthetic_must_be_labelled() -> None:
    with pytest.raises(ValidationError, match="must carry the 'SYNTHETIC' label"):
        _provenance(label="daily bars")


def test_provider_data_cannot_be_labelled_synthetic() -> None:
    with pytest.raises(ValidationError, match="must not be labelled synthetic"):
        _provenance(data_type="PROVIDER_DATA", label="synthetic bars")


@pytest.mark.parametrize(
    "created",
    [datetime(2026, 1, 1), datetime(2026, 1, 1, tzinfo=timezone(timedelta(hours=-5)))],  # noqa: DTZ001
)
def test_created_timestamp_must_be_utc(created: datetime) -> None:
    with pytest.raises(ValidationError):
        _provenance(created_utc=created)


def test_hash_must_be_sha256() -> None:
    with pytest.raises(ValidationError):
        _provenance(dataset_hash="fixture_hash")


def test_shipped_synthetic_fixture_is_valid(synthetic_fixture_dir: Path) -> None:
    raw = (synthetic_fixture_dir / "synthetic_price_series_v1.json").read_text(encoding="utf-8")
    document = json.loads(raw)
    provenance = DatasetProvenance.model_validate_json(json.dumps(document["provenance"]))
    canonical = json.dumps(document["data"], sort_keys=True, separators=(",", ":")).encode()
    assert provenance.data_type == "SYNTHETIC_FIXTURE"
    assert provenance.dataset_hash == hashlib.sha256(canonical).hexdigest()
