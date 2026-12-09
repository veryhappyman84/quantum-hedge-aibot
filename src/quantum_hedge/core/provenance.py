"""Dataset provenance and synthetic-data isolation.

Every dataset carries provenance. Synthetic fixtures are permitted only in an
explicit ``TEST`` run context; they can never enter research runs, and the
system never silently substitutes synthetic data for provider data.
"""

from datetime import timedelta
from typing import Literal, Protocol

from pydantic import AwareDatetime, field_validator, model_validator

from quantum_hedge.core.errors import SyntheticDataViolationError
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


def authorize_dataset_use(
    provenance: DatasetProvenance,
    *,
    context: RunContext,
    policy: SyntheticDataPolicy,
) -> None:
    """Fail closed unless the dataset may be used in ``context`` under ``policy``."""
    if provenance.data_type != "SYNTHETIC_FIXTURE":
        return
    if context != "TEST":
        raise SyntheticDataViolationError(
            f"synthetic dataset {provenance.dataset_id!r} cannot be used in a {context} run"
        )
    if policy.allow_synthetic_production_data:
        raise SyntheticDataViolationError("policy allows synthetic production data; refusing")
    if not policy.allow_synthetic_test_fixtures:
        raise SyntheticDataViolationError("synthetic test fixtures are disabled by policy")
