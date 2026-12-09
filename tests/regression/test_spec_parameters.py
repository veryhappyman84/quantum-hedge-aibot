"""Pin shipped parameters to Technical Specification v1.0.

Any change to these values is a parameter change that requires owner approval
(spec sections 1 and 16: "no silent parameter changes"). Update the spec
reference, CHANGELOG and this test together.
"""

import pytest

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.strategies import (
    S01EquityPairsConfig,
    S02SpyVersusConfig,
    S03SectorNeutralConfig,
    S04FuturesSpreadsConfig,
    S05SpotFuturesBasisConfig,
)


def test_system_values(bundle: ConfigBundle) -> None:
    system = bundle.system
    assert system.project.version == "0.1.0"
    assert system.project.timezone == "America/New_York"
    assert system.portfolio.initial_virtual_nav == 500_000
    assert system.data.allow_synthetic_test_fixtures is True


def test_risk_values(bundle: ConfigBundle) -> None:
    risk = bundle.risk
    assert (risk.standard_trade_risk_pct, risk.maximum_trade_risk_pct) == (0.25, 0.50)
    assert (risk.daily_soft_stop_pct, risk.daily_hard_stop_pct) == (0.75, 1.00)
    assert (risk.weekly_loss_limit_pct, risk.monthly_loss_limit_pct) == (2.00, 4.00)
    assert risk.maximum_drawdown_pct == 10.00
    assert risk.maximum_margin_utilization_pct == 35  # consolidated spec value
    assert risk.maximum_gross_exposure_pct == 150
    assert (risk.var_confidence, risk.expected_shortfall_confidence) == (0.95, 0.975)


def test_s01_values(bundle: ConfigBundle) -> None:
    s01 = bundle.strategies["S01"]
    assert isinstance(s01, S01EquityPairsConfig)
    assert (s01.watch_z, s01.entry_z, s01.exit_z, s01.invalidation_z) == (1.5, 2.0, 0.5, 3.5)
    assert s01.max_holding_sessions == 20  # consolidated spec value
    assert s01.half_life_range == (2.0, 30.0)
    assert s01.correlation_windows == (20, 60, 120, 252)


def test_s02_values(bundle: ConfigBundle) -> None:
    s02 = bundle.strategies["S02"]
    assert isinstance(s02, S02SpyVersusConfig)
    assert s02.primary_window == 120
    assert s02.momentum.skip_recent_sessions == 5
    assert s02.momentum.minimum_percentile == 0.90


def test_s03_values(bundle: ConfigBundle) -> None:
    s03 = bundle.strategies["S03"]
    assert isinstance(s03, S03SectorNeutralConfig)
    assert (s03.max_vif, s03.max_condition_number) == (5.0, 100)
    assert s03.basket.maximum_single_name_weight == 0.10


def test_s04_values(bundle: ConfigBundle) -> None:
    s04 = bundle.strategies["S04"]
    assert isinstance(s04, S04FuturesSpreadsConfig)
    assert len(s04.intermarket.pairs) == 14
    assert len(s04.treasury.pairs) == 5
    assert s04.contract_policy.use_continuous_prices_for_pnl is False


def test_s05_values(bundle: ConfigBundle) -> None:
    s05 = bundle.strategies["S05"]
    assert isinstance(s05, S05SpotFuturesBasisConfig)
    assert s05.min_net_edge_bps == 10  # consolidated spec value
    assert (s05.min_days_to_expiry, s05.max_days_to_expiry) == (7, 365)


def test_backtesting_values(bundle: ConfigBundle) -> None:
    bt = bundle.backtesting
    assert (bt.training_sessions, bt.validation_sessions, bt.test_sessions) == (504, 126, 63)
    assert bt.embargo_sessions == 20
    assert bt.random_seed == 42
    assert bt.cost_stress_multipliers == (1, 2, 3, 5)


@pytest.mark.parametrize(
    ("profile", "weights"),
    [
        ("S01", [25, 20, 15, 15, 15, 5, 5]),
        ("S02-A", [20, 20, 20, 15, 15, 5, 5]),
        ("S03", [20, 20, 15, 15, 15, 10, 5]),
        ("S04-statistical", [20, 15, 15, 15, 15, 10, 10]),
        ("S05", [0, 15, 10, 25, 10, 0, 40]),
    ],
)
def test_ranking_weights(bundle: ConfigBundle, profile: str, weights: list[int]) -> None:
    assert bundle.ranking.profiles[profile] == tuple(weights)


def test_universe_counts(bundle: ConfigBundle) -> None:
    universe = bundle.universe
    assert len(universe.sectors) == 11
    assert all(len(s.seed_pairs) == 3 for s in universe.sectors.values())
    assert len(universe.all_futures_roots()) == 41
