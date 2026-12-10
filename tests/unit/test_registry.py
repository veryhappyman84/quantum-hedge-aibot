"""Strategy registry (metadata only)."""

import importlib

import pytest
from pydantic import ValidationError

from quantum_hedge.core.errors import RegistryError
from quantum_hedge.strategies.registry import (
    STRATEGY_REGISTRY,
    StrategyDefinition,
    StrategyVariant,
    build_registry,
    get_strategy,
    strategy_ids,
)


def _definition(sid: str, variants: tuple[StrategyVariant, ...] = ()) -> StrategyDefinition:
    return StrategyDefinition(
        strategy_id=sid,
        name=f"Test {sid}",
        package="pkg",
        config_file="f.yaml",
        roadmap_stage=3,
        variants=variants,
    )


@pytest.mark.acceptance("ST00-008")
def test_all_five_strategies_registered() -> None:
    assert strategy_ids() == ("S01", "S02", "S03", "S04", "S05")


@pytest.mark.acceptance("ST00-008")
def test_approved_variants_registered() -> None:
    assert [v.variant_id for v in get_strategy("S02").variants] == ["S02-A", "S02-B"]
    assert [v.variant_id for v in get_strategy("S04").variants] == ["S04-A", "S04-B", "S04-C"]


@pytest.mark.acceptance("ST00-009")
def test_ids_unique() -> None:
    ids = list(STRATEGY_REGISTRY)
    variants = [v.variant_id for d in STRATEGY_REGISTRY.values() for v in d.variants]
    assert len(ids) == len(set(ids))
    assert len(variants) == len(set(variants))


@pytest.mark.acceptance("ST00-009")
def test_duplicate_strategy_id_rejected() -> None:
    with pytest.raises(RegistryError, match="duplicate strategy id S01"):
        build_registry([_definition("S01"), _definition("S01")])


def test_duplicate_variant_rejected() -> None:
    variant = StrategyVariant(variant_id="S02-A", name="x")
    with pytest.raises(RegistryError, match="duplicate variant id"):
        build_registry([_definition("S02", (variant, variant))])


def test_foreign_variant_rejected() -> None:
    with pytest.raises(RegistryError, match="does not belong"):
        build_registry([_definition("S01", (StrategyVariant(variant_id="S02-A", name="x"),))])


def test_unknown_strategy_lookup() -> None:
    with pytest.raises(RegistryError, match="unknown strategy id"):
        get_strategy("S99")


def test_registry_is_read_only() -> None:
    with pytest.raises(TypeError):
        STRATEGY_REGISTRY["S06"] = _definition("S06")  # type: ignore[index]


@pytest.mark.parametrize("sid", ["S01", "S02", "S03", "S04", "S05"])
def test_every_strategy_unimplemented_and_non_executable(sid: str) -> None:
    definition = get_strategy(sid)
    assert definition.implementation_status == "NOT_IMPLEMENTED"
    assert definition.execution_allowed is False
    module = importlib.import_module(definition.package)
    assert getattr(module, "STRATEGY_ID", None) == sid


def test_execution_allowed_cannot_be_true() -> None:
    with pytest.raises(ValidationError):
        StrategyDefinition.model_validate(
            {
                "strategy_id": "S01",
                "name": "x",
                "package": "p",
                "config_file": "f",
                "roadmap_stage": 3,
                "execution_allowed": True,
            }
        )


@pytest.mark.parametrize("sid", ["S1", "s01", "S10", "X01"])
def test_strategy_id_format(sid: str) -> None:
    with pytest.raises(ValidationError):
        _definition(sid)
