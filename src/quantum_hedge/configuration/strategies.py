"""Schemas for ``config/strategies/*.yaml``.

These are parameter schemas only. All thresholds are provisional research
hypotheses (spec section 1) and no strategy logic exists in Stage 00.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from quantum_hedge.configuration.common import (
    NonNegativeFloat,
    NonNegativeInt,
    OpenUnitFloat,
    Pair,
    PositiveFloat,
    PositiveInt,
    UnitFloat,
    VersionedConfig,
    check_distinct_pairs,
    check_unique,
    check_window_list,
    check_z_thresholds,
)
from quantum_hedge.core.immutable import FrozenList, TupleInput
from quantum_hedge.core.models import DisabledFlag, RequiredFlag, ResearchMode, StrictModel, Symbol


class StrategyConfigBase(VersionedConfig):
    strategy_id: str
    mode: ResearchMode


# --------------------------------------------------------------------------- S01


class S01EquityPairsConfig(StrategyConfigBase):
    strategy_id: Literal["S01"]
    formation_sessions: PositiveInt
    minimum_observations: PositiveInt
    refit_sessions: PositiveInt
    correlation_windows: FrozenList[int]
    min_correlation_60d: UnitFloat
    min_correlation_120d: UnitFloat
    cointegration: Literal["engle_granger"]
    max_pvalue: OpenUnitFloat
    max_fdr_qvalue: OpenUnitFloat
    hedge_method: Literal["OLS"]
    alternative_hedge_methods: FrozenList[Literal["rolling_ols", "kalman_filter"]]
    max_relative_beta_instability: PositiveFloat
    half_life_range: Annotated[tuple[float, float], TupleInput]
    zscore_window: PositiveInt
    watch_z: PositiveFloat
    entry_z: PositiveFloat
    exit_z: PositiveFloat
    invalidation_z: PositiveFloat
    max_holding_sessions: PositiveInt
    earnings_blackout_sessions: NonNegativeInt
    require_short_availability: bool
    require_borrow_cost: bool

    @model_validator(mode="after")
    def _consistent(self) -> "S01EquityPairsConfig":
        check_window_list(self.correlation_windows, where="S01 correlation_windows")
        check_unique(self.alternative_hedge_methods, where="S01 alternative_hedge_methods")
        check_z_thresholds(
            exit_z=self.exit_z,
            watch_z=self.watch_z,
            entry_z=self.entry_z,
            invalidation_z=self.invalidation_z,
        )
        if self.minimum_observations > self.formation_sessions:
            msg = "S01 minimum_observations must not exceed formation_sessions"
            raise ValueError(msg)
        low, high = self.half_life_range
        if not 0 < low < high:
            msg = f"S01 half_life_range must satisfy 0 < low < high, got {self.half_life_range}"
            raise ValueError(msg)
        return self


# --------------------------------------------------------------------------- S02


class S02MeanReversion(StrictModel):
    require_stationary_price_spread: RequiredFlag
    entry_z: PositiveFloat
    exit_z: PositiveFloat
    invalidation_z: PositiveFloat
    max_half_life: PositiveFloat

    @model_validator(mode="after")
    def _z(self) -> "S02MeanReversion":
        check_z_thresholds(
            exit_z=self.exit_z, entry_z=self.entry_z, invalidation_z=self.invalidation_z
        )
        return self


class S02Momentum(StrictModel):
    lookbacks: FrozenList[int]
    skip_recent_sessions: NonNegativeInt
    minimum_percentile: UnitFloat

    @model_validator(mode="after")
    def _windows(self) -> "S02Momentum":
        check_window_list(self.lookbacks, where="S02 momentum lookbacks")
        if self.skip_recent_sessions >= self.lookbacks[0]:
            msg = "S02 skip_recent_sessions must be shorter than the shortest lookback"
            raise ValueError(msg)
        return self


class S02SpyVersusConfig(StrategyConfigBase):
    strategy_id: Literal["S02"]
    benchmark: Literal["SPY"]
    beta_windows: FrozenList[int]
    primary_window: PositiveInt
    min_r_squared: OpenUnitFloat
    max_beta_instability: PositiveFloat
    residual_accumulation_window: PositiveInt
    zscore_window: PositiveInt
    mean_reversion: S02MeanReversion
    momentum: S02Momentum
    conflict_policy: Literal["CONFLICTING_HYPOTHESES"]

    @model_validator(mode="after")
    def _consistent(self) -> "S02SpyVersusConfig":
        check_window_list(self.beta_windows, where="S02 beta_windows")
        if self.primary_window not in self.beta_windows:
            msg = "S02 primary_window must be one of beta_windows"
            raise ValueError(msg)
        return self


# --------------------------------------------------------------------------- S03


class S03Basket(StrictModel):
    minimum_long_candidates: PositiveInt
    minimum_short_candidates: PositiveInt
    maximum_single_name_weight: UnitFloat
    maximum_market_beta: NonNegativeFloat
    maximum_sector_net_exposure: NonNegativeFloat


class S03SectorNeutralConfig(StrategyConfigBase):
    strategy_id: Literal["S03"]
    market: Literal["SPY"]
    orthogonalize_sector: bool
    leave_one_out_sector_basket: bool
    require_point_in_time_weights: bool
    regression_sessions: PositiveInt
    minimum_observations: PositiveInt
    max_vif: Annotated[float, Field(gt=1)]
    max_condition_number: Annotated[float, Field(gt=1)]
    robust_standard_errors: bool
    residual_window: PositiveInt
    zscore_window: PositiveInt
    entry_z: PositiveFloat
    exit_z: PositiveFloat
    invalidation_z: PositiveFloat
    max_holding_sessions: PositiveInt
    earnings_blackout_sessions: NonNegativeInt
    basket: S03Basket

    @model_validator(mode="after")
    def _consistent(self) -> "S03SectorNeutralConfig":
        check_z_thresholds(
            exit_z=self.exit_z, entry_z=self.entry_z, invalidation_z=self.invalidation_z
        )
        if self.minimum_observations > self.regression_sessions:
            msg = "S03 minimum_observations must not exceed regression_sessions"
            raise ValueError(msg)
        return self


# --------------------------------------------------------------------------- S04

ContractSlot = Annotated[str, StringConstraints(pattern=r"^M([1-9]|1[0-2])$")]


class S04Intermarket(StrictModel):
    pairs: FrozenList[Pair]
    formation_sessions: PositiveInt
    correlation_window: PositiveInt
    min_correlation: UnitFloat
    max_cointegration_pvalue: OpenUnitFloat
    zscore_window: PositiveInt
    entry_z: PositiveFloat
    exit_z: PositiveFloat
    invalidation_z: PositiveFloat

    @model_validator(mode="after")
    def _consistent(self) -> "S04Intermarket":
        check_distinct_pairs(self.pairs, where="S04 intermarket pairs")
        check_z_thresholds(
            exit_z=self.exit_z, entry_z=self.entry_z, invalidation_z=self.invalidation_z
        )
        return self


class S04Calendar(StrictModel):
    roots: FrozenList[Symbol]
    contract_pairs: FrozenList[Annotated[tuple[ContractSlot, ContractSlot], TupleInput]]
    minimum_seasonal_years: PositiveInt
    preferred_seasonal_years: PositiveInt

    @model_validator(mode="after")
    def _consistent(self) -> "S04Calendar":
        check_unique(self.roots, where="S04 calendar roots")
        for near, far in self.contract_pairs:
            if int(near[1:]) >= int(far[1:]):
                msg = f"S04 calendar pair {near}/{far}: near contract must precede far contract"
                raise ValueError(msg)
        check_distinct_pairs(self.contract_pairs, where="S04 calendar contract_pairs")
        if self.minimum_seasonal_years > self.preferred_seasonal_years:
            msg = "S04 minimum_seasonal_years must not exceed preferred_seasonal_years"
            raise ValueError(msg)
        return self


class S04Treasury(StrictModel):
    pairs: FrozenList[Pair]

    @model_validator(mode="after")
    def _consistent(self) -> "S04Treasury":
        check_distinct_pairs(self.pairs, where="S04 treasury pairs")
        return self


class S04ContractPolicy(StrictModel):
    min_days_before_expiry: PositiveInt
    min_days_before_first_notice: PositiveInt
    roll_method: Literal["volume_open_interest"]
    allow_physical_delivery: DisabledFlag
    require_verified_multiplier: RequiredFlag
    require_verified_tick_value: RequiredFlag
    use_actual_contracts: RequiredFlag
    use_continuous_prices_for_pnl: DisabledFlag


class S04FuturesSpreadsConfig(StrategyConfigBase):
    strategy_id: Literal["S04"]
    intermarket: S04Intermarket
    calendar: S04Calendar
    treasury: S04Treasury
    contract_policy: S04ContractPolicy

    def referenced_roots(self) -> frozenset[str]:
        """Every futures root referenced by this configuration."""
        roots = {r for pair in self.intermarket.pairs for r in pair}
        roots |= set(self.calendar.roots)
        roots |= {r for pair in self.treasury.pairs for r in pair}
        return frozenset(roots)


# --------------------------------------------------------------------------- S05


class S05SpotFuturesBasisConfig(StrategyConfigBase):
    strategy_id: Literal["S05"]
    models: FrozenList[Literal["equity_index_carry", "commodity_carry", "fx_carry", "crypto_basis"]]
    max_quote_skew_seconds: PositiveFloat
    max_quote_age_seconds: PositiveFloat
    min_days_to_expiry: PositiveInt
    max_days_to_expiry: PositiveInt
    require_bid_ask: RequiredFlag
    allow_daily_indicative_basis: bool
    allow_etf_proxy: bool
    label_proxy_as_non_exact: RequiredFlag
    min_net_edge_bps: PositiveFloat
    require_positive_stressed_edge: RequiredFlag
    require_short_availability_for_reverse: RequiredFlag
    allow_physical_delivery: DisabledFlag
    perpetual_funding_enabled: DisabledFlag

    @model_validator(mode="after")
    def _consistent(self) -> "S05SpotFuturesBasisConfig":
        check_unique(self.models, where="S05 models")
        if not self.models:
            msg = "S05 requires at least one model"
            raise ValueError(msg)
        if self.min_days_to_expiry >= self.max_days_to_expiry:
            msg = "S05 min_days_to_expiry must be below max_days_to_expiry"
            raise ValueError(msg)
        if self.max_quote_skew_seconds > self.max_quote_age_seconds:
            msg = "S05 max_quote_skew_seconds must not exceed max_quote_age_seconds"
            raise ValueError(msg)
        return self


StrategyConfig = (
    S01EquityPairsConfig
    | S02SpyVersusConfig
    | S03SectorNeutralConfig
    | S04FuturesSpreadsConfig
    | S05SpotFuturesBasisConfig
)

STRATEGY_CONFIG_MODELS: Mapping[str, type[StrategyConfigBase]] = MappingProxyType(
    {
        "S01": S01EquityPairsConfig,
        "S02": S02SpyVersusConfig,
        "S03": S03SectorNeutralConfig,
        "S04": S04FuturesSpreadsConfig,
        "S05": S05SpotFuturesBasisConfig,
    }
)
