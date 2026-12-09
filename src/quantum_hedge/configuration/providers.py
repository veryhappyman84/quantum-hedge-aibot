"""Schema for ``config/providers.yaml``.

Stage 00: providers are candidates only. None is selected, enabled, paid for or
granted trading permissions. Access is read-only by contract.
"""

from typing import Literal

from pydantic import model_validator

from quantum_hedge.configuration.common import VersionedConfig, check_unique
from quantum_hedge.core.immutable import FrozenList
from quantum_hedge.core.models import DisabledFlag, NonEmptyStr, Slug, StrictModel

ProviderCategory = Literal[
    "market_data", "reference_data", "fundamental_data", "macro_data", "exchange_data"
]


class ProviderCandidate(StrictModel):
    provider_id: Slug
    display_name: NonEmptyStr
    categories: FrozenList[ProviderCategory]
    status: Literal["CANDIDATE_NOT_SELECTED"]
    access: Literal["READ_ONLY"]
    enabled: DisabledFlag
    paid_subscription_connected: DisabledFlag
    trading_permissions: DisabledFlag


class ProvidersConfig(VersionedConfig):
    allow_paid_providers: DisabledFlag
    allow_broker_trading_api: DisabledFlag
    allow_silent_synthetic_substitution: DisabledFlag
    candidates: FrozenList[ProviderCandidate]

    @model_validator(mode="after")
    def _unique_ids(self) -> "ProvidersConfig":
        check_unique([c.provider_id for c in self.candidates], where="provider ids")
        return self
