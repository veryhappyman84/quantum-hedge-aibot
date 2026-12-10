"""Module imports (ST00-014) and the read-only provider contract."""

import importlib

import pytest
from pydantic import ValidationError

import quantum_hedge
from quantum_hedge.market_data.interfaces import MarketDataProvider, ProviderCapabilities

REQUIRED_MODULES = [
    "quantum_hedge",
    "quantum_hedge.core",
    "quantum_hedge.core.errors",
    "quantum_hedge.core.models",
    "quantum_hedge.core.provenance",
    "quantum_hedge.core.safety",
    "quantum_hedge.configuration",
    "quantum_hedge.configuration.loader",
    "quantum_hedge.configuration.settings",
    "quantum_hedge.market_data",
    "quantum_hedge.market_data.interfaces",
    "quantum_hedge.instruments",
    "quantum_hedge.statistics",
    "quantum_hedge.strategies",
    "quantum_hedge.strategies.registry",
    "quantum_hedge.strategies.s01_equity_pairs",
    "quantum_hedge.strategies.s02_spy_versus",
    "quantum_hedge.strategies.s03_sector_neutral",
    "quantum_hedge.strategies.s04_futures_spreads",
    "quantum_hedge.strategies.s05_spot_futures_basis",
    "quantum_hedge.ranking",
    "quantum_hedge.backtesting",
    "quantum_hedge.risk",
    "quantum_hedge.portfolio",
    "quantum_hedge.ai_research",
    "quantum_hedge.api",
    "quantum_hedge.notifications",
    "quantum_hedge.storage",
    "quantum_hedge.monitoring",
    "quantum_hedge.cli",
]


@pytest.mark.acceptance("ST00-014")
@pytest.mark.parametrize("name", REQUIRED_MODULES)
def test_module_imports(name: str) -> None:
    module = importlib.import_module(name)
    assert module.__doc__, f"{name} must document its purpose"


def test_package_metadata() -> None:
    assert quantum_hedge.__version__ == "0.1.0"
    assert quantum_hedge.OPERATING_MODE == "RESEARCH_ONLY"


def _capabilities(**overrides: object) -> ProviderCapabilities:
    fields: dict[str, object] = {
        "provider_id": "fake_provider",
        "asset_classes": ["equity"],
        "supports_daily": True,
        "supports_intraday": False,
        "entitlement_verified": False,
        "typical_latency_seconds": None,
        "missing_fields": ["borrow_rate"],
        "read_only": True,
    }
    fields.update(overrides)
    return ProviderCapabilities.model_validate(fields)


class _FakeProvider:
    """Synthetic in-memory provider used only to exercise the protocol shape."""

    @property
    def provider_id(self) -> str:
        return "fake_provider"

    def capabilities(self) -> ProviderCapabilities:
        return _capabilities()


def test_provider_protocol_shape() -> None:
    provider = _FakeProvider()
    assert isinstance(provider, MarketDataProvider)
    assert provider.capabilities().read_only is True


def test_provider_must_be_read_only() -> None:
    with pytest.raises(ValidationError, match="mandatory"):
        _capabilities(read_only=False)


def test_provider_capabilities_reject_unknown_fields() -> None:
    with pytest.raises(ValidationError, match="Extra inputs"):
        _capabilities(can_trade=True)
