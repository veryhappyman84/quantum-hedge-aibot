"""Schema for ``config/risk.yaml`` (independent virtual risk engine).

Percent-suffixed values are percentage points: ``0.25`` means 0.25 %.
"""

from typing import Literal

from pydantic import model_validator

from quantum_hedge.configuration.common import (
    OpenUnitFloat,
    PercentPoints,
    PositiveInt,
    VersionedConfig,
)


class RiskConfig(VersionedConfig):
    initial_nav: PositiveInt
    currency: Literal["USD"]
    standard_trade_risk_pct: PercentPoints
    maximum_trade_risk_pct: PercentPoints
    daily_soft_stop_pct: PercentPoints
    daily_hard_stop_pct: PercentPoints
    weekly_loss_limit_pct: PercentPoints
    monthly_loss_limit_pct: PercentPoints
    correlated_group_risk_pct: PercentPoints
    total_open_risk_pct: PercentPoints
    maximum_drawdown_pct: PercentPoints
    minimum_liquidity_reserve_pct: PercentPoints
    maximum_gross_exposure_pct: float
    maximum_margin_utilization_pct: PercentPoints
    maximum_single_issuer_exposure_pct: PercentPoints
    maximum_sector_gross_exposure_pct: PercentPoints
    var_confidence: OpenUnitFloat
    expected_shortfall_confidence: OpenUnitFloat

    @model_validator(mode="after")
    def _ordered_limits(self) -> "RiskConfig":
        checks: list[tuple[bool, str]] = [
            (
                self.standard_trade_risk_pct <= self.maximum_trade_risk_pct,
                "standard_trade_risk_pct must not exceed maximum_trade_risk_pct",
            ),
            (
                self.maximum_trade_risk_pct <= self.total_open_risk_pct,
                "maximum_trade_risk_pct must not exceed total_open_risk_pct",
            ),
            (
                self.correlated_group_risk_pct <= self.total_open_risk_pct,
                "correlated_group_risk_pct must not exceed total_open_risk_pct",
            ),
            (
                self.daily_soft_stop_pct < self.daily_hard_stop_pct,
                "daily_soft_stop_pct must be below daily_hard_stop_pct",
            ),
            (
                self.daily_hard_stop_pct
                <= self.weekly_loss_limit_pct
                <= self.monthly_loss_limit_pct
                <= self.maximum_drawdown_pct,
                "loss limits must satisfy daily_hard <= weekly <= monthly <= maximum_drawdown",
            ),
            (
                0 < self.maximum_gross_exposure_pct <= 1000,
                "maximum_gross_exposure_pct must be in (0, 1000]",
            ),
            (
                self.var_confidence < self.expected_shortfall_confidence,
                "var_confidence must be below expected_shortfall_confidence",
            ),
        ]
        failures = [message for ok, message in checks if not ok]
        if failures:
            raise ValueError("; ".join(failures))
        return self

    def risk_budget_usd(self, risk_pct: float) -> float:
        """Risk budget in USD for a percentage-point risk level: NAV * pct / 100."""
        return self.initial_nav * risk_pct / 100.0
