"""Dataset provenance, integrity and synthetic-data isolation (AUD-006).

* Every dataset carries a :class:`DatasetProvenance` record.
* :func:`authorize_dataset_use` verifies the SHA-256 of the actual dataset bytes
  against the record - metadata alone is never trusted.
* The run context (``TEST`` or ``RESEARCH``) is derived from validated runtime
  settings, not chosen by the caller. Only ``QH_ENVIRONMENT=test`` yields ``TEST``.
* Synthetic fixtures are permitted only in the ``TEST`` context; they can never
  enter research runs, and the system never silently substitutes synthetic data
  for provider data.

Stage 00 scope: these are validation primitives, not a production trust boundary.
Before any data ingestion, the gate in ``docs/decisions/ADR-0006`` (OI-021, items
G1-G7) must be implemented: application-owned immutable run context, no caller-controlled
TEST authorisation at ingestion boundaries, immutable content-addressed snapshots, source
identity and manifest verification, synthetic/provider separation, no silent substitution.
"""

import hashlib
import hmac
import json
from datetime import timedelta
from typing import Literal, Protocol

from pydantic import AwareDatetime, field_validator, model_validator

from quantum_hedge.core.errors import DatasetIntegrityError, SyntheticDataViolationError
from quantum_hedge.core.models import NonEmptyStr, Sha256Hex, StrictModel

DataType = Literal["SYNTHETIC_FIXTURE", "PROVIDER_DATA"]
RunContext = Literal["TEST", "RESEARCH"]

SYNTHETIC_LABEL_MARKER = "SYNTHETIC"


class DatasetProvenance(StrictModel):
    """Provenance record attached to every dataset."""

    data_type: DataType
    source: NonEmptyStr
    dataset_id: NonEmptyStr
    dataset_hash: Sha256Hex
    created_utc: AwareDatetime
    label: NonEmptyStr

    @field_validator("created_utc")
    @classmethod
    def _must_be_utc(cls, value: AwareDatetime) -> AwareDatetime:
        if value.utcoffset() != timedelta(0):
            msg = "created_utc must be in UTC"
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def _synthetic_must_be_labelled(self) -> "DatasetProvenance":
        is_labelled = SYNTHETIC_LABEL_MARKER in self.label.upper()
        if self.data_type == "SYNTHETIC_FIXTURE" and not is_labelled:
            msg = f"synthetic datasets must carry the {SYNTHETIC_LABEL_MARKER!r} label"
            raise ValueError(msg)
        if self.data_type == "PROVIDER_DATA" and is_labelled:
            msg = "provider datasets must not be labelled synthetic"
            raise ValueError(msg)
        return self


class SyntheticDataPolicy(Protocol):
    """Structural view of the ``data`` section of ``system.yaml``."""

    @property
    def allow_synthetic_test_fixtures(self) -> bool: ...
    @property
    def allow_synthetic_production_data(self) -> bool: ...


class RunContextSource(Protocol):
    """Structural view of validated runtime settings (``RuntimeSettings``)."""

    @property
    def environment(self) -> str: ...


def sha256_hex(payload: bytes) -> str:
    """SHA-256 hex digest of ``payload``."""
    return hashlib.sha256(payload).hexdigest()


def canonical_json_bytes(value: object) -> bytes:
    """Deterministic JSON encoding used to hash JSON-structured fixtures."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )


def resolve_run_context(runtime: RunContextSource) -> RunContext:
    """Derive the run context from validated runtime settings. Only ``test`` is ``TEST``."""
    return "TEST" if runtime.environment == "test" else "RESEARCH"


def verify_dataset_bytes(
    provenance: DatasetProvenance, payload: bytes | bytearray | memoryview
) -> None:
    """Raise :class:`DatasetIntegrityError` unless ``payload`` matches ``provenance``."""
    if not isinstance(provenance, DatasetProvenance):
        raise DatasetIntegrityError("a validated DatasetProvenance record is required")
    if not isinstance(payload, bytes | bytearray | memoryview):
        raise DatasetIntegrityError("dataset payload must be bytes")
    actual = sha256_hex(bytes(payload))
    if not hmac.compare_digest(actual, provenance.dataset_hash):
        raise DatasetIntegrityError(
            f"dataset {provenance.dataset_id!r}: SHA-256 mismatch "
            f"(declared {provenance.dataset_hash[:12]}..., actual {actual[:12]}...)"
        )


def authorize_dataset_use(
    provenance: DatasetProvenance,
    payload: bytes | bytearray | memoryview,
    *,
    runtime: RunContextSource,
    policy: SyntheticDataPolicy,
) -> RunContext:
    """Verify integrity and policy; return the trusted run context or fail closed."""
    verify_dataset_bytes(provenance, payload)
    context = resolve_run_context(runtime)
    if provenance.data_type != "SYNTHETIC_FIXTURE":
        return context
    if context != "TEST":
        raise SyntheticDataViolationError(
            f"synthetic dataset {provenance.dataset_id!r} cannot be used in a {context} run"
        )
    if policy.allow_synthetic_production_data:
        raise SyntheticDataViolationError("policy allows synthetic production data; refusing")
    if not policy.allow_synthetic_test_fixtures:
        raise SyntheticDataViolationError("synthetic test fixtures are disabled by policy")
    return context
