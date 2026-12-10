"""Dataset provenance, integrity and synthetic-data isolation (ST00-010, AUD-006)."""

import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.settings import load_runtime_settings
from quantum_hedge.core.errors import DatasetIntegrityError, SyntheticDataViolationError
from quantum_hedge.core.provenance import (
    DatasetProvenance,
    authorize_dataset_use,
    canonical_json_bytes,
    resolve_run_context,
    sha256_hex,
    verify_dataset_bytes,
)

PAYLOAD = b"SYNTHETIC unit-test payload"


def _provenance(payload: bytes = PAYLOAD, **overrides: Any) -> DatasetProvenance:
    fields: dict[str, Any] = {
        "data_type": "SYNTHETIC_FIXTURE",
        "source": "unit test",
        "dataset_id": "synthetic_unit",
        "dataset_hash": sha256_hex(payload),
        "created_utc": datetime(2026, 1, 1, tzinfo=UTC),
        "label": "SYNTHETIC_FIXTURE - tests only",
    }
    fields.update(overrides)
    return DatasetProvenance(**fields)


class _Policy:
    def __init__(self, *, fixtures: bool, production: bool) -> None:
        self.allow_synthetic_test_fixtures = fixtures
        self.allow_synthetic_production_data = production


TEST_RUNTIME = load_runtime_settings({"QH_ENVIRONMENT": "test"})


# ------------------------------------------------------------------ trusted context


@pytest.mark.acceptance("ST00-010")
@pytest.mark.parametrize(
    ("environment", "expected"),
    [("test", "TEST"), ("development", "RESEARCH"), ("ci", "RESEARCH"), ("container", "RESEARCH")],
)
def test_run_context_derived_from_settings(environment: str, expected: str) -> None:
    runtime = load_runtime_settings({"QH_ENVIRONMENT": environment})
    assert resolve_run_context(runtime) == expected


def test_default_environment_is_research_context() -> None:
    assert resolve_run_context(load_runtime_settings({})) == "RESEARCH"


# ------------------------------------------------------------------ synthetic isolation


@pytest.mark.acceptance("ST00-010")
def test_synthetic_allowed_in_test_context(bundle: ConfigBundle) -> None:
    context = authorize_dataset_use(
        _provenance(), PAYLOAD, runtime=TEST_RUNTIME, policy=bundle.system.data
    )
    assert context == "TEST"


@pytest.mark.acceptance("ST00-010")
@pytest.mark.parametrize("environment", ["development", "ci", "container"])
def test_synthetic_rejected_outside_test_context(bundle: ConfigBundle, environment: str) -> None:
    runtime = load_runtime_settings({"QH_ENVIRONMENT": environment})
    with pytest.raises(SyntheticDataViolationError, match="RESEARCH run"):
        authorize_dataset_use(_provenance(), PAYLOAD, runtime=runtime, policy=bundle.system.data)


@pytest.mark.acceptance("ST00-010")
def test_synthetic_rejected_when_fixtures_disabled() -> None:
    with pytest.raises(SyntheticDataViolationError, match="disabled"):
        authorize_dataset_use(
            _provenance(),
            PAYLOAD,
            runtime=TEST_RUNTIME,
            policy=_Policy(fixtures=False, production=False),
        )


def test_synthetic_rejected_if_policy_is_tampered() -> None:
    with pytest.raises(SyntheticDataViolationError, match="production"):
        authorize_dataset_use(
            _provenance(),
            PAYLOAD,
            runtime=TEST_RUNTIME,
            policy=_Policy(fixtures=True, production=True),
        )


def test_provider_data_allowed_in_research(bundle: ConfigBundle) -> None:
    payload = b"vendor daily bars"
    provider = _provenance(payload, data_type="PROVIDER_DATA", label="vendor daily bars")
    runtime = load_runtime_settings({"QH_ENVIRONMENT": "development"})
    assert (
        authorize_dataset_use(provider, payload, runtime=runtime, policy=bundle.system.data)
        == "RESEARCH"
    )


# ------------------------------------------------------------------ integrity (AUD-006)


def test_hash_verified_against_actual_bytes() -> None:
    verify_dataset_bytes(_provenance(), PAYLOAD)
    verify_dataset_bytes(_provenance(), bytearray(PAYLOAD))


@pytest.mark.parametrize("tampered", [PAYLOAD + b" ", PAYLOAD[:-1], b"", b"x" * 64])
def test_tampered_bytes_rejected(tampered: bytes) -> None:
    with pytest.raises(DatasetIntegrityError, match="SHA-256 mismatch"):
        verify_dataset_bytes(_provenance(), tampered)


def test_matching_metadata_with_wrong_bytes_rejected_before_policy(bundle: ConfigBundle) -> None:
    provider = _provenance(b"real", data_type="PROVIDER_DATA", label="vendor bars")
    with pytest.raises(DatasetIntegrityError):
        authorize_dataset_use(
            provider, b"substituted", runtime=TEST_RUNTIME, policy=bundle.system.data
        )


def test_unvalidated_provenance_rejected() -> None:
    with pytest.raises(DatasetIntegrityError, match="validated DatasetProvenance"):
        verify_dataset_bytes({"dataset_hash": sha256_hex(PAYLOAD)}, PAYLOAD)  # type: ignore[arg-type]


def test_non_bytes_payload_rejected() -> None:
    with pytest.raises(DatasetIntegrityError, match="must be bytes"):
        verify_dataset_bytes(_provenance(), PAYLOAD.decode())  # type: ignore[arg-type]


# ------------------------------------------------------------------ record validation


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
    assert provenance.data_type == "SYNTHETIC_FIXTURE"
    verify_dataset_bytes(provenance, canonical_json_bytes(document["data"]))
