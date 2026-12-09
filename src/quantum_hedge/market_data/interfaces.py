"""Read-only market data provider contract (spec section 3).

Adapters must declare capabilities, entitlements, latency and missing fields.
The contract is read-only by construction: there is no method for anything
other than describing and (from Stage 01) retrieving data.
"""

from typing import Literal, Protocol, runtime_checkable

from quantum_hedge.configuration.common import NonNegativeFloat
from quantum_hedge.core.immutable import FrozenList
from quantum_hedge.core.models import RequiredFlag, Slug, StrictModel

AssetClass = Literal["equity", "etf", "future", "index", "fx", "metal", "crypto", "rates", "macro"]


class ProviderCapabilities(StrictModel):
    """Self-declared capabilities of a read-only provider adapter."""

    provider_id: Slug
    asset_classes: FrozenList[AssetClass]
    supports_daily: bool
    supports_intraday: bool
    entitlement_verified: bool
    typical_latency_seconds: NonNegativeFloat | None
    missing_fields: FrozenList[str]
    read_only: RequiredFlag


@runtime_checkable
class MarketDataProvider(Protocol):
    """Structural interface every Stage 01+ provider adapter must satisfy."""

    @property
    def provider_id(self) -> str: ...

    def capabilities(self) -> ProviderCapabilities: ...
