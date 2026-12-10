"""AUD-001: validated configuration is deeply immutable."""

import copy
import dataclasses
import pickle
from types import MappingProxyType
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


# ---------------------------------------------------------------- AUD-001-R1 backing store


class TestFrozenDictBackingStore:
    """The internal backing mapping must not be mutable through any public path."""

    def test_direct_data_item_assignment_rejected(self) -> None:
        frozen: Any = FrozenDict({"a": 1})
        with pytest.raises(TypeError):
            frozen._data["a"] = 2
        with pytest.raises(TypeError):
            frozen._data["new"] = 3
        assert dict(frozen) == {"a": 1}

    def test_direct_data_item_deletion_rejected(self) -> None:
        frozen: Any = FrozenDict({"a": 1})
        with pytest.raises(TypeError):
            del frozen._data["a"]
        assert "a" in frozen

    @pytest.mark.parametrize("method", ["clear", "pop", "popitem", "update", "setdefault"])
    def test_backing_store_has_no_mutating_methods(self, method: str) -> None:
        frozen: Any = FrozenDict({"a": 1})
        assert not hasattr(frozen._data, method)

    def test_backing_store_is_mapping_proxy(self) -> None:
        frozen: Any = FrozenDict({"a": 1})
        assert isinstance(frozen._data, MappingProxyType)

    def test_nested_mappings_and_lists_deep_frozen(self) -> None:
        source: Any = {"outer": {"inner": [1, {"x": [2, 3]}]}, "tags": {"a", "b"}}
        frozen: Any = FrozenDict(source)
        assert type(frozen["outer"]).__name__ == "FrozenDict"
        assert type(frozen["outer"]["inner"]) is tuple
        assert type(frozen["outer"]["inner"][1]).__name__ == "FrozenDict"
        assert type(frozen["tags"]) is frozenset
        with pytest.raises(TypeError):
            frozen["outer"]["inner2"] = 1
        with pytest.raises(TypeError):
            frozen["outer"]._data["inner"] = ()
        source["outer"]["inner"].append(99)
        assert frozen["outer"]["inner"] == (1, FrozenDict({"x": (2, 3)}))

    def test_strategy_registry_backing_store_immutable(self) -> None:
        registry: Any = STRATEGY_REGISTRY
        assert type(registry).__name__ == "FrozenDict"
        with pytest.raises(TypeError):
            registry._data["S06"] = None
        with pytest.raises(TypeError):
            del registry._data["S01"]
        assert tuple(registry) == ("S01", "S02", "S03", "S04", "S05")

    def test_ranking_profile_backing_store_immutable(self, bundle: ConfigBundle) -> None:
        profiles: Any = bundle.ranking.profiles
        with pytest.raises(TypeError):
            profiles._data["S01"] = (100, 0, 0, 0, 0, 0, 0)
        with pytest.raises(TypeError):
            del profiles._data["S05"]
        assert profiles["S01"] == (25, 20, 15, 15, 15, 5, 5)

    def test_bundle_strategies_and_sectors_backing_store_immutable(
        self, bundle: ConfigBundle
    ) -> None:
        mappings: tuple[Any, ...] = (
            bundle.strategies,
            bundle.universe.sectors,
            bundle.universe.futures_roots,
        )
        for mapping in mappings:
            backing: Any = mapping._data
            with pytest.raises(TypeError):
                backing["injected"] = None

    def test_hash_consistency(self, bundle: ConfigBundle) -> None:
        a = FrozenDict({"x": {"y": [1, 2]}, "z": 3})
        b = FrozenDict({"z": 3, "x": {"y": (1, 2)}})
        assert a == b
        assert hash(a) == hash(b)
        assert hash(a) == hash(a)
        assert hash(bundle.ranking.profiles) == hash(FrozenDict(dict(bundle.ranking.profiles)))

    def test_fingerprint_consistent_after_mutation_attempts(self, bundle: ConfigBundle) -> None:
        before = bundle.fingerprint
        mappings: tuple[Any, ...] = (bundle.strategies, bundle.ranking.profiles, STRATEGY_REGISTRY)
        for mapping in mappings:
            backing: Any = mapping._data
            with pytest.raises(TypeError):
                backing["S01"] = None
            with pytest.raises(AttributeError):
                backing.clear()
        assert bundle.fingerprint == before
        assert load_config_bundle(CONFIG_DIR).fingerprint == before

    def test_serialization_round_trip(self, bundle: ConfigBundle) -> None:
        universe = bundle.universe
        as_json = universe.model_dump_json()
        restored = UniverseConfig.model_validate_json(as_json)
        assert restored == universe
        assert isinstance(restored.sectors, FrozenDict)
        dumped = bundle.ranking.model_dump()
        assert type(dumped["profiles"]) is dict

    def test_pickle_and_deepcopy(self, bundle: ConfigBundle) -> None:
        nested = FrozenDict({"a": {"b": [1, 2]}})
        restored = pickle.loads(pickle.dumps(nested))  # noqa: S301 - own object
        assert restored == nested
        assert isinstance(restored._data, MappingProxyType)
        assert hash(restored) == hash(nested)
        assert copy.deepcopy(nested) is nested
        assert copy.copy(nested) is nested
        universe = pickle.loads(pickle.dumps(bundle.universe))  # noqa: S301
        assert universe == bundle.universe
        assert copy.deepcopy(bundle.universe) == bundle.universe
