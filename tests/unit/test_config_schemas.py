"""Schemas for universe, risk, providers, backtesting, ranking and strategy configs."""

from collections.abc import Callable
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from quantum_hedge.configuration.backtesting import BacktestingConfig
from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.providers import ProvidersConfig
from quantum_hedge.configuration.ranking import RankingConfig
from quantum_hedge.configuration.risk import RiskConfig
from quantum_hedge.configuration.strategies import (
    S01EquityPairsConfig,
    S02SpyVersusConfig,
    S03SectorNeutralConfig,
    S04FuturesSpreadsConfig,
    S05SpotFuturesBasisConfig,
)
from quantum_hedge.configuration.universe import UniverseConfig

RawLoader = Callable[[str], dict[str, Any]]

ALL_MODELS: list[tuple[str, type[BaseModel]]] = [
    ("universe.yaml", UniverseConfig),
    ("risk.yaml", RiskConfig),
    ("providers.yaml", ProvidersConfig),
    ("backtesting.yaml", BacktestingConfig),
    ("ranking.yaml", RankingConfig),
    ("strategies/s01_equity_pairs.yaml", S01EquityPairsConfig),
    ("strategies/s02_spy_versus.yaml", S02SpyVersusConfig),
    ("strategies/s03_sector_neutral.yaml", S03SectorNeutralConfig),
    ("strategies/s04_futures_spreads.yaml", S04FuturesSpreadsConfig),
    ("strategies/s05_spot_futures_basis.yaml", S05SpotFuturesBasisConfig),
]


def _reject(model: type[BaseModel], data: dict[str, Any], match: str | None = None) -> None:
    with pytest.raises(ValidationError, match=match):
        model.model_validate(data)


@pytest.mark.acceptance("ST00-001")
@pytest.mark.parametrize(("relative", "model"), ALL_MODELS)
def test_shipped_files_validate(load_raw: RawLoader, relative: str, model: type[BaseModel]) -> None:
    model.model_validate(load_raw(relative))


@pytest.mark.acceptance("ST00-002")
@pytest.mark.parametrize(("relative", "model"), ALL_MODELS)
def test_unknown_top_level_key_rejected(
    load_raw: RawLoader, relative: str, model: type[BaseModel]
) -> None:
    data = load_raw(relative)
    data["typo_field"] = True
    _reject(model, data, "Extra inputs are not permitted")


@pytest.mark.acceptance("ST00-012")
@pytest.mark.parametrize(("relative", "model"), ALL_MODELS)
def test_config_version_required(
    load_raw: RawLoader, relative: str, model: type[BaseModel]
) -> None:
    data = load_raw(relative)
    del data["config_version"]
    _reject(model, data, "config_version")


@pytest.mark.acceptance("ST00-004")
@pytest.mark.parametrize(("relative", "model"), ALL_MODELS[5:])
def test_strategy_mode_must_be_research_only(
    load_raw: RawLoader, relative: str, model: type[BaseModel]
) -> None:
    data = load_raw(relative)
    data["mode"] = "LIVE"
    _reject(model, data, "mode")


# ------------------------------------------------------------------ universe


def test_universe_requires_all_11_sectors(load_raw: RawLoader) -> None:
    data = load_raw("universe.yaml")
    del data["sectors"]["utilities"]
    _reject(UniverseConfig, data, "missing=\\['utilities'\\]")


def test_universe_rejects_self_pair(load_raw: RawLoader) -> None:
    data = load_raw("universe.yaml")
    data["sectors"]["energy"]["seed_pairs"].append(["XOM", "XOM"])
    _reject(UniverseConfig, data, "self-pair")


def test_universe_rejects_reversed_duplicate_pair(load_raw: RawLoader) -> None:
    data = load_raw("universe.yaml")
    data["sectors"]["energy"]["seed_pairs"].append(["CVX", "XOM"])
    _reject(UniverseConfig, data, "duplicate pair")


def test_universe_rejects_spy_in_comparison_etfs(load_raw: RawLoader) -> None:
    data = load_raw("universe.yaml")
    data["index_etfs"].append("SPY")
    _reject(UniverseConfig, data, "self-pair")


def test_universe_rejects_duplicate_futures_root(load_raw: RawLoader) -> None:
    data = load_raw("universe.yaml")
    data["futures_roots"]["metals"].append("ES")
    _reject(UniverseConfig, data, "futures roots")


@pytest.mark.parametrize("symbol", ["xom", "", "TOO-LONG-SYMBOL-NAME", "BAD SYMBOL"])
def test_universe_rejects_malformed_symbols(load_raw: RawLoader, symbol: str) -> None:
    data = load_raw("universe.yaml")
    data["index_etfs"].append(symbol)
    _reject(UniverseConfig, data)


# ------------------------------------------------------------------ risk


def test_risk_budget_matches_spec(bundle: ConfigBundle) -> None:
    risk = bundle.risk
    assert risk.risk_budget_usd(risk.standard_trade_risk_pct) == pytest.approx(1250.0)
    assert risk.risk_budget_usd(risk.maximum_trade_risk_pct) == pytest.approx(2500.0)


@pytest.mark.parametrize(
    ("key", "value", "match"),
    [
        ("standard_trade_risk_pct", 0.75, "standard_trade_risk_pct"),
        ("daily_soft_stop_pct", 1.5, "daily_soft_stop_pct"),
        ("weekly_loss_limit_pct", 0.5, "loss limits"),
        ("expected_shortfall_confidence", 0.90, "var_confidence"),
        ("correlated_group_risk_pct", 5.0, "correlated_group_risk_pct"),
        ("maximum_gross_exposure_pct", 0.0, "maximum_gross_exposure_pct"),
        ("maximum_margin_utilization_pct", 150.0, None),
        ("var_confidence", 1.0, None),
    ],
)
def test_risk_limits_must_be_coherent(
    load_raw: RawLoader, key: str, value: float, match: str | None
) -> None:
    data = load_raw("risk.yaml")
    data[key] = value
    _reject(RiskConfig, data, match)


# ------------------------------------------------------------------ providers


@pytest.mark.parametrize("flag", ["enabled", "paid_subscription_connected", "trading_permissions"])
def test_provider_candidates_cannot_be_enabled(load_raw: RawLoader, flag: str) -> None:
    data = load_raw("providers.yaml")
    data["candidates"][0][flag] = True
    _reject(ProvidersConfig, data, "prohibited")


@pytest.mark.parametrize(
    "flag",
    ["allow_paid_providers", "allow_broker_trading_api", "allow_silent_synthetic_substitution"],
)
def test_provider_global_flags_locked(load_raw: RawLoader, flag: str) -> None:
    data = load_raw("providers.yaml")
    data[flag] = True
    _reject(ProvidersConfig, data, "prohibited")


def test_provider_access_must_be_read_only(load_raw: RawLoader) -> None:
    data = load_raw("providers.yaml")
    data["candidates"][0]["access"] = "READ_WRITE"
    _reject(ProvidersConfig, data)


def test_provider_ids_unique(load_raw: RawLoader) -> None:
    data = load_raw("providers.yaml")
    data["candidates"].append(dict(data["candidates"][0]))
    _reject(ProvidersConfig, data, "duplicate")


# ------------------------------------------------------------------ backtesting


def test_holdout_optimization_prohibited(load_raw: RawLoader) -> None:
    data = load_raw("backtesting.yaml")
    data["allow_holdout_optimization"] = True
    _reject(BacktestingConfig, data, "prohibited")


@pytest.mark.parametrize("multipliers", [[2, 3], [1, 3, 2], [1, 1], [], [0.5, 1]])
def test_cost_multipliers_validated(load_raw: RawLoader, multipliers: list[float]) -> None:
    data = load_raw("backtesting.yaml")
    data["cost_stress_multipliers"] = multipliers
    _reject(BacktestingConfig, data)


def test_minimum_history_not_above_preferred(load_raw: RawLoader) -> None:
    data = load_raw("backtesting.yaml")
    data["minimum_history_years"] = 20
    _reject(BacktestingConfig, data, "minimum_history_years")


# ------------------------------------------------------------------ ranking


def test_ranking_weights_must_sum_to_100(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["profiles"]["S01"] = [25, 20, 15, 15, 15, 5, 6]
    _reject(RankingConfig, data, "sum to 100")


def test_ranking_weight_count(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["profiles"]["S01"] = [50, 50]
    _reject(RankingConfig, data, "expected 7 weights")


def test_ranking_components_fixed(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["components"] = list(reversed(data["components"]))
    _reject(RankingConfig, data, "components")


def test_ranking_tiers_descending(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["tiers"]["high"] = 95
    _reject(RankingConfig, data, "descending")


def test_ranking_profile_cannot_be_active_and_pending(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["profiles"]["S02-B"] = [20, 20, 20, 15, 15, 5, 5]
    _reject(RankingConfig, data, "both active and pending")


@pytest.mark.parametrize("profile", ["S01-Z", "S03-B", "S05-extra", "S02-C"])
def test_ranking_rejects_unapproved_variant_profiles(load_raw: RawLoader, profile: str) -> None:
    """AUD-005: prefix matches (S01-Z passes 'S01') are no longer sufficient."""
    data = load_raw("ranking.yaml")
    data["profiles"][profile] = [25, 20, 15, 15, 15, 5, 5]
    _reject(RankingConfig, data, "unapproved ranking profiles")


@pytest.mark.parametrize("profile", ["S01", "S02-A", "S03", "S04-statistical", "S05"])
def test_ranking_requires_every_approved_active_profile(load_raw: RawLoader, profile: str) -> None:
    data = load_raw("ranking.yaml")
    del data["profiles"][profile]
    _reject(RankingConfig, data, "missing")


def test_ranking_requires_pending_profiles(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["pending_profiles"] = [p for p in data["pending_profiles"] if p["profile"] != "S02-B"]
    _reject(RankingConfig, data, r"missing.*S02-B")


def test_pending_profile_cannot_be_promoted_without_approval(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["pending_profiles"] = [p for p in data["pending_profiles"] if p["profile"] != "S02-B"]
    data["profiles"]["S02-B"] = [20, 20, 20, 15, 15, 5, 5]
    _reject(RankingConfig, data, "without approved weights")


def test_ranking_no_silent_renormalization(load_raw: RawLoader) -> None:
    data = load_raw("ranking.yaml")
    data["missing_score_policy"] = "RENORMALIZE"
    _reject(RankingConfig, data)


# ------------------------------------------------------------------ strategies


@pytest.mark.parametrize(
    ("relative", "model", "path", "value"),
    [
        ("strategies/s01_equity_pairs.yaml", S01EquityPairsConfig, ("entry_z",), 4.0),
        ("strategies/s01_equity_pairs.yaml", S01EquityPairsConfig, ("watch_z",), 0.4),
        ("strategies/s02_spy_versus.yaml", S02SpyVersusConfig, ("mean_reversion", "exit_z"), 2.5),
        ("strategies/s03_sector_neutral.yaml", S03SectorNeutralConfig, ("invalidation_z",), 1.0),
        (
            "strategies/s04_futures_spreads.yaml",
            S04FuturesSpreadsConfig,
            ("intermarket", "exit_z"),
            3.0,
        ),
    ],
)
def test_z_threshold_ordering_enforced(
    load_raw: RawLoader,
    relative: str,
    model: type[BaseModel],
    path: tuple[str, ...],
    value: float,
) -> None:
    data = load_raw(relative)
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    _reject(model, data, "z-score thresholds")


def test_s01_half_life_range_ordered(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s01_equity_pairs.yaml")
    data["half_life_range"] = [30, 2]
    _reject(S01EquityPairsConfig, data, "half_life_range")


def test_s01_observations_within_formation(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s01_equity_pairs.yaml")
    data["minimum_observations"] = 300
    _reject(S01EquityPairsConfig, data, "minimum_observations")


@pytest.mark.parametrize(
    ("windows", "match"), [([60, 20], "ascending"), ([0, 20], "ascending"), ([], "at least one")]
)
def test_s01_windows_validated(load_raw: RawLoader, windows: list[int], match: str) -> None:
    data = load_raw("strategies/s01_equity_pairs.yaml")
    data["correlation_windows"] = windows
    _reject(S01EquityPairsConfig, data, match)


def test_s02_primary_window_in_beta_windows(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s02_spy_versus.yaml")
    data["primary_window"] = 90
    _reject(S02SpyVersusConfig, data, "primary_window")


def test_s02_stationary_spread_required(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s02_spy_versus.yaml")
    data["mean_reversion"]["require_stationary_price_spread"] = False
    _reject(S02SpyVersusConfig, data, "mandatory")


def test_s02_skip_shorter_than_lookback(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s02_spy_versus.yaml")
    data["momentum"]["skip_recent_sessions"] = 20
    _reject(S02SpyVersusConfig, data, "skip_recent_sessions")


def test_s03_observations_within_regression(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s03_sector_neutral.yaml")
    data["minimum_observations"] = 400
    _reject(S03SectorNeutralConfig, data, "minimum_observations")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("use_continuous_prices_for_pnl", True),
        ("allow_physical_delivery", True),
        ("use_actual_contracts", False),
        ("require_verified_multiplier", False),
    ],
)
def test_s04_contract_policy_locked(load_raw: RawLoader, key: str, value: bool) -> None:
    data = load_raw("strategies/s04_futures_spreads.yaml")
    data["contract_policy"][key] = value
    _reject(S04FuturesSpreadsConfig, data)


@pytest.mark.parametrize("pair", [["M3", "M1"], ["M2", "M2"], ["M0", "M1"], ["M1", "M13"]])
def test_s04_calendar_pairs_validated(load_raw: RawLoader, pair: list[str]) -> None:
    data = load_raw("strategies/s04_futures_spreads.yaml")
    data["calendar"]["contract_pairs"].append(pair)
    _reject(S04FuturesSpreadsConfig, data)


def test_s04_seasonal_years_ordered(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s04_futures_spreads.yaml")
    data["calendar"]["minimum_seasonal_years"] = 15
    _reject(S04FuturesSpreadsConfig, data, "seasonal")


def test_s04_rejects_duplicate_intermarket_pair(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s04_futures_spreads.yaml")
    data["intermarket"]["pairs"].append(["NQ", "ES"])
    _reject(S04FuturesSpreadsConfig, data, "duplicate pair")


def test_s04_rejects_treasury_self_pair(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s04_futures_spreads.yaml")
    data["treasury"]["pairs"].append(["ZN", "ZN"])
    _reject(S04FuturesSpreadsConfig, data, "self-pair")


@pytest.mark.parametrize(
    ("key", "value", "match"),
    [
        ("perpetual_funding_enabled", True, "prohibited"),
        ("require_bid_ask", False, "mandatory"),
        ("require_positive_stressed_edge", False, "mandatory"),
        ("label_proxy_as_non_exact", False, "mandatory"),
        ("min_days_to_expiry", 400, "min_days_to_expiry"),
        ("max_quote_skew_seconds", 10, "max_quote_skew_seconds"),
        ("models", [], "at least one model"),
        ("models", ["fx_carry", "fx_carry"], "duplicate"),
        ("min_net_edge_bps", 0, None),
    ],
)
def test_s05_constraints(load_raw: RawLoader, key: str, value: object, match: str | None) -> None:
    data = load_raw("strategies/s05_spot_futures_basis.yaml")
    data[key] = value
    _reject(S05SpotFuturesBasisConfig, data, match)


def test_strategy_id_must_match_file(load_raw: RawLoader) -> None:
    data = load_raw("strategies/s01_equity_pairs.yaml")
    data["strategy_id"] = "S02"
    _reject(S01EquityPairsConfig, data, "strategy_id")
