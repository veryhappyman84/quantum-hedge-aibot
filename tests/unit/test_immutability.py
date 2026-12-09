"""AUD-001: validated configuration is deeply immutable."""

import copy
import dataclasses
import pickle
from typing import Any

import pytest
from pydantic import ValidationError

from quantum_hedge.configuration.loader import CORE_FILES, ConfigBundle, load_config_bundle
from quantum_hedge.configuration.strategies import (
    STRATEGY_CONFIG_MODELS,
    S01EquityPairsConfig,
    S04FuturesSpreadsConfig,
)
from quantum_hedge.configuration.universe import UniverseConfig
from quantum_hedge.core.immutable import FrozenDict
from quantum_hedge.strategies.registry import STRATEGY_REGISTRY
from tests.conftest import CONFIG_DIR


def _mutations(bundle: ConfigBundle) -> list[tuple[str, Any]]:
    """Attempted in-place mutations; ``Any`` defeats static checks so runtime guards are tested."""
    s01: Any = bundle.strategies["S01"]
    s04: Any = bundle.strategies["S04"]
    assert type(bundle.strategies["S01"]) is S01EquityPairsConfig
    assert type(bundle.strategies["S04"]) is S04FuturesSpreadsConfig
    b: Any = bundle
    registry: Any = STRATEGY_REGISTRY
    core_files: Any = CORE_FILES
    models: Any = STRATEGY_CONFIG_MODELS
    return [
        ("universe.sectors[new]", lambda: b.universe.sectors.__setitem__("x", None)),
        ("universe.sectors.pop", lambda: b.universe.sectors.pop("energy")),
        (
            "seed_pairs.append",
            lambda: b.universe.sectors["energy"].seed_pairs.append(("A", "B")),
        ),
        (
            "futures_roots[metals].append",
            lambda: b.universe.futures_roots["metals"].append("ZZ"),
        ),
        ("index_etfs[0]=", lambda: b.universe.index_etfs.__setitem__(0, "SPY")),
        ("ranking.profiles[S01][0]=", lambda: b.ranking.profiles["S01"].__setitem__(0, 100)),
        ("ranking.profiles[new]", lambda: b.ranking.profiles.__setitem__("S09", (100,))),
        ("ranking.components.reverse", lambda: b.ranking.components.reverse()),  # noqa: PLW0108
        ("strategies[S01]=", lambda: b.strategies.__setitem__("S01", None)),
        ("strategies.clear", lambda: b.strategies.clear()),  # noqa: PLW0108
        ("s01.correlation_windows.append", lambda: s01.correlation_windows.append(5)),
        ("s04.intermarket.pairs.append", lambda: s04.intermarket.pairs.append(("A", "B"))),
        ("cost_multipliers.append", lambda: b.backtesting.cost_stress_multipliers.append(0.5)),
        ("providers.candidates.append", lambda: b.providers.candidates.append(None)),
        ("registry[S06]=", lambda: registry.__setitem__("S06", None)),
        ("CORE_FILES[new]=", lambda: core_files.__setitem__("x.yaml", None)),
        ("STRATEGY_CONFIG_MODELS[S06]=", lambda: models.__setitem__("S06", None)),
    ]


@pytest.mark.parametrize("index", range(17))
def test_nested_containers_cannot_be_mutated(bundle: ConfigBundle, index: int) -> None:
    _, mutate = _mutations(bundle)[index]
    with pytest.raises((TypeError, AttributeError)):
        mutate()


def test_mutation_attempts_leave_bundle_and_fingerprint_unchanged(bundle: ConfigBundle) -> None:
    before = (bundle.fingerprint, bundle.universe, bundle.ranking, dict(bundle.strategies))
    for _, mutate in _mutations(bundle):
        with pytest.raises((TypeError, AttributeError)):
            mutate()
    assert (bundle.fingerprint, bundle.universe, bundle.ranking, dict(bundle.strategies)) == before
    assert load_config_bundle(CONFIG_DIR).fingerprint == bundle.fingerprint


@pytest.mark.parametrize("field", ["system", "strategies", "fingerprint", "ranking"])
def test_bundle_attributes_cannot_be_reassigned(bundle: ConfigBundle, field: str) -> None:
    with pytest.raises(dataclasses.FrozenInstanceError):
        setattr(bundle, field, None)


def test_model_attributes_cannot_be_reassigned(bundle: ConfigBundle) -> None:
    with pytest.raises(ValidationError, match="frozen"):
        bundle.ranking.profiles = FrozenDict()  # type: ignore[misc]


def test_validated_model_holds_no_reference_to_input(load_raw: Any) -> None:
    raw = load_raw("universe.yaml")
    universe = UniverseConfig.model_validate(raw)
    raw["sectors"]["energy"]["seed_pairs"].append(["AAA", "BBB"])
    raw["sectors"]["energy"]["benchmark"] = "XXX"
    raw["index_etfs"].clear()
    raw["futures_roots"]["metals"].append("ZZ")
    assert ("AAA", "BBB") not in universe.sectors["energy"].seed_pairs
    assert universe.sectors["energy"].benchmark == "XLE"
    assert universe.index_etfs == ("QQQ", "IWM", "DIA", "RSP")
    assert "ZZ" not in universe.futures_roots["metals"]


def test_containers_are_tuples_and_frozen_dicts(bundle: ConfigBundle) -> None:
    assert isinstance(bundle.strategies, FrozenDict)
    assert isinstance(bundle.universe.sectors, FrozenDict)
    assert isinstance(bundle.ranking.profiles, FrozenDict)
    assert isinstance(bundle.ranking.profiles["S01"], tuple)
    assert isinstance(bundle.universe.sectors["energy"].seed_pairs[0], tuple)


def test_strict_element_validation_preserved(load_raw: Any) -> None:
    raw = load_raw("universe.yaml")
    raw["index_etfs"] = ["QQQ", 5]
    with pytest.raises(ValidationError):
        UniverseConfig.model_validate(raw)


def test_validated_models_are_hashable(bundle: ConfigBundle) -> None:
    assert hash(bundle.universe) == hash(bundle.universe.model_copy())
    assert hash(bundle.ranking)


def test_model_dump_round_trips(bundle: ConfigBundle) -> None:
    dumped = bundle.universe.model_dump()
    assert isinstance(dumped["sectors"], dict)
    assert (
        UniverseConfig.model_validate(
            {
                **dumped,
                "sectors": {
                    k: {**v, "seed_pairs": [list(p) for p in v["seed_pairs"]]}
                    for k, v in dumped["sectors"].items()
                },
            }
        )
        == bundle.universe
    )


class TestFrozenDict:
    def test_read_only(self) -> None:
        frozen = FrozenDict({"a": 1})
        with pytest.raises(TypeError):
            frozen["b"] = 2  # type: ignore[index]
        with pytest.raises(TypeError):
            frozen._data = {}
        with pytest.raises(TypeError):
            del frozen._data

    def test_copies_input(self) -> None:
        source = {"a": 1}
        frozen = FrozenDict(source)
        source["a"] = 2
        assert frozen["a"] == 1

    def test_mapping_protocol(self) -> None:
        frozen = FrozenDict({"a": 1, "b": 2})
        assert len(frozen) == 2
        assert list(frozen) == ["a", "b"]
        assert frozen == {"a": 1, "b": 2}
        assert frozen != {"a": 1}
        assert frozen.__eq__(5) is NotImplemented
        assert "FrozenDict" in repr(frozen)
        assert FrozenDict() == {}

    def test_hash_pickle_copy(self) -> None:
        frozen = FrozenDict({"a": (1, 2)})
        assert hash(frozen) == hash(FrozenDict({"a": (1, 2)}))
        assert pickle.loads(pickle.dumps(frozen)) == frozen  # noqa: S301 - own object
        assert copy.deepcopy(frozen) == frozen
        assert copy.copy(frozen) == frozen
