"""Strategy registry: metadata only.

The registry declares the five approved research strategies so configuration,
documentation and tests can reference stable identifiers. It contains no
scanning, signal or execution logic. Every entry is ``NOT_IMPLEMENTED`` in
Stage 00 and ``execution_allowed`` is fixed to ``False``.
"""

from collections.abc import Iterable, Mapping
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from quantum_hedge.core.errors import RegistryError
from quantum_hedge.core.immutable import FrozenDict
from quantum_hedge.core.models import NonEmptyStr, StrictModel

StrategyId = Annotated[str, StringConstraints(pattern=r"^S0[1-9]$")]
VariantId = Annotated[str, StringConstraints(pattern=r"^S0[1-9]-[A-Z]$")]


class StrategyVariant(StrictModel):
    variant_id: VariantId
    name: NonEmptyStr


class StrategyDefinition(StrictModel):
    strategy_id: StrategyId
    name: NonEmptyStr
    package: NonEmptyStr
    config_file: NonEmptyStr
    roadmap_stage: Annotated[int, Field(ge=1, le=12)]
    variants: tuple[StrategyVariant, ...] = ()
    implementation_status: Literal["NOT_IMPLEMENTED"] = "NOT_IMPLEMENTED"
    execution_allowed: Literal[False] = False


def build_registry(definitions: Iterable[StrategyDefinition]) -> Mapping[str, StrategyDefinition]:
    """Build an immutable registry, rejecting duplicate strategy or variant identifiers."""
    registry: dict[str, StrategyDefinition] = {}
    variant_ids: set[str] = set()
    for definition in definitions:
        if definition.strategy_id in registry:
            raise RegistryError(f"duplicate strategy id {definition.strategy_id}")
        for variant in definition.variants:
            if not variant.variant_id.startswith(definition.strategy_id + "-"):
                raise RegistryError(
                    f"variant {variant.variant_id} does not belong to {definition.strategy_id}"
                )
            if variant.variant_id in variant_ids:
                raise RegistryError(f"duplicate variant id {variant.variant_id}")
            variant_ids.add(variant.variant_id)
        registry[definition.strategy_id] = definition
    return FrozenDict(registry)


_DEFINITIONS: tuple[StrategyDefinition, ...] = (
    StrategyDefinition(
        strategy_id="S01",
        name="Equity Pairs Trading",
        package="quantum_hedge.strategies.s01_equity_pairs",
        config_file="strategies/s01_equity_pairs.yaml",
        roadmap_stage=3,
    ),
    StrategyDefinition(
        strategy_id="S02",
        name="SPY Versus Relative Value",
        package="quantum_hedge.strategies.s02_spy_versus",
        config_file="strategies/s02_spy_versus.yaml",
        roadmap_stage=4,
        variants=(
            StrategyVariant(variant_id="S02-A", name="Mean Reversion"),
            StrategyVariant(variant_id="S02-B", name="Relative Momentum"),
        ),
    ),
    StrategyDefinition(
        strategy_id="S03",
        name="Sector Neutral Statistical Arbitrage",
        package="quantum_hedge.strategies.s03_sector_neutral",
        config_file="strategies/s03_sector_neutral.yaml",
        roadmap_stage=5,
    ),
    StrategyDefinition(
        strategy_id="S04",
        name="Futures Spread Research",
        package="quantum_hedge.strategies.s04_futures_spreads",
        config_file="strategies/s04_futures_spreads.yaml",
        roadmap_stage=6,
        variants=(
            StrategyVariant(variant_id="S04-A", name="Intermarket Futures Spreads"),
            StrategyVariant(variant_id="S04-B", name="Calendar Spreads"),
            StrategyVariant(variant_id="S04-C", name="Treasury Yield Curve Spreads"),
        ),
    ),
    StrategyDefinition(
        strategy_id="S05",
        name="Spot-Futures Basis Arbitrage",
        package="quantum_hedge.strategies.s05_spot_futures_basis",
        config_file="strategies/s05_spot_futures_basis.yaml",
        roadmap_stage=7,
    ),
)

STRATEGY_REGISTRY: Mapping[str, StrategyDefinition] = build_registry(_DEFINITIONS)


def strategy_ids() -> tuple[str, ...]:
    """Registered strategy identifiers in canonical order."""
    return tuple(STRATEGY_REGISTRY)


def get_strategy(strategy_id: str) -> StrategyDefinition:
    """Return a registered strategy definition or raise :class:`RegistryError`."""
    try:
        return STRATEGY_REGISTRY[strategy_id]
    except KeyError:
        raise RegistryError(f"unknown strategy id {strategy_id!r}") from None
