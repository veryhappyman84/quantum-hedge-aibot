"""Property-based tests (Hypothesis) for the configuration contract."""

import copy
from typing import Any

import pytest
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from quantum_hedge.configuration.common import check_z_thresholds
from quantum_hedge.configuration.ranking import RankingConfig
from quantum_hedge.configuration.system import SystemConfig
from quantum_hedge.configuration.yaml_loader import load_yaml_file
from tests.conftest import CONFIG_DIR

BASE_SYSTEM = load_yaml_file(CONFIG_DIR / "system.yaml")
BASE_RANKING = load_yaml_file(CONFIG_DIR / "ranking.yaml")
SECTIONS = ("project", "portfolio", "execution", "data", "security")
PROPERTY_SETTINGS = settings(
    max_examples=150, deadline=None, suppress_health_check=[HealthCheck.too_slow]
)


def _system() -> dict[str, Any]:
    return copy.deepcopy(BASE_SYSTEM)


@pytest.mark.acceptance("ST00-005")
@pytest.mark.acceptance("ST00-006")
@PROPERTY_SETTINGS
@given(live=st.booleans(), orders=st.booleans(), broker=st.booleans(), real=st.booleans())
def test_config_valid_iff_every_execution_flag_false(
    live: bool, orders: bool, broker: bool, real: bool
) -> None:
    data = _system()
    data["execution"] = {
        "live_trading_enabled": live,
        "order_submission_enabled": orders,
        "broker_trading_enabled": broker,
    }
    data["portfolio"]["real_money_enabled"] = real
    if any((live, orders, broker, real)):
        with pytest.raises(ValidationError):
            SystemConfig.model_validate(data)
    else:
        SystemConfig.model_validate(data)


@pytest.mark.acceptance("ST00-002")
@PROPERTY_SETTINGS
@given(
    section=st.sampled_from((None, *SECTIONS)),
    key=st.text(alphabet="abcdefghijklmnopqrstuvwxyz_", min_size=1, max_size=30),
    value=st.one_of(st.booleans(), st.integers(), st.text(max_size=10)),
)
def test_any_unknown_key_is_rejected(section: str | None, key: str, value: object) -> None:
    data = _system()
    target = data if section is None else data[section]
    if key in target:
        return
    target[key] = value
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(data)


@pytest.mark.acceptance("ST00-004")
@PROPERTY_SETTINGS
@given(mode=st.text(max_size=30).filter(lambda m: m != "RESEARCH_ONLY"))
def test_any_mode_other_than_research_only_rejected(mode: str) -> None:
    data = _system()
    data["project"]["mode"] = mode
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(data)


@pytest.mark.acceptance("ST00-003")
@PROPERTY_SETTINGS
@given(
    value=st.one_of(
        st.text(max_size=10),
        st.floats(allow_nan=True),
        st.none(),
        st.lists(st.integers(), max_size=3),
    )
)
def test_nav_rejects_non_integers(value: object) -> None:
    data = _system()
    data["portfolio"]["initial_virtual_nav"] = value
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(data)


finite = st.floats(min_value=-10, max_value=10, allow_nan=False, allow_infinity=False)


@PROPERTY_SETTINGS
@given(exit_z=finite, entry_z=finite, invalidation_z=finite)
def test_z_threshold_check_matches_definition(
    exit_z: float, entry_z: float, invalidation_z: float
) -> None:
    valid = 0 < exit_z < entry_z < invalidation_z
    if valid:
        check_z_thresholds(exit_z=exit_z, entry_z=entry_z, invalidation_z=invalidation_z)
    else:
        with pytest.raises(ValueError, match="z-score thresholds"):
            check_z_thresholds(exit_z=exit_z, entry_z=entry_z, invalidation_z=invalidation_z)


@PROPERTY_SETTINGS
@given(weights=st.lists(st.integers(min_value=0, max_value=100), min_size=7, max_size=7))
def test_ranking_profile_accepted_iff_weights_sum_to_100(weights: list[int]) -> None:
    data = copy.deepcopy(BASE_RANKING)
    data["profiles"]["S01"] = weights
    if sum(weights) == 100:
        RankingConfig.model_validate(data)
    else:
        with pytest.raises(ValidationError, match="sum to 100"):
            RankingConfig.model_validate(data)
