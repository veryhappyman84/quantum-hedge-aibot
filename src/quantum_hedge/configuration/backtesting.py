"""Schema for ``config/backtesting.yaml``."""

from itertools import pairwise
from typing import Annotated, Literal

from pydantic import Field, model_validator

from quantum_hedge.configuration.common import NonNegativeInt, PositiveInt, VersionedConfig
from quantum_hedge.core.immutable import FrozenList
from quantum_hedge.core.models import DisabledFlag, RequiredFlag

CostMultiplier = Annotated[float, Field(ge=1)]


class BacktestingConfig(VersionedConfig):
    preferred_history_years: PositiveInt
    minimum_history_years: PositiveInt
    training_sessions: PositiveInt
    validation_sessions: PositiveInt
    test_sessions: PositiveInt
    step_sessions: PositiveInt
    purge_overlapping_labels: RequiredFlag
    embargo_sessions: NonNegativeInt
    final_holdout_sessions: PositiveInt
    allow_holdout_optimization: DisabledFlag
    fill: Literal["next_eligible_bar"]
    cost_stress_multipliers: FrozenList[CostMultiplier]
    bootstrap_method: Literal["block_bootstrap"]
    bootstrap_simulations: PositiveInt
    random_seed: NonNegativeInt

    @model_validator(mode="after")
    def _consistent(self) -> "BacktestingConfig":
        if self.minimum_history_years > self.preferred_history_years:
            msg = "minimum_history_years must not exceed preferred_history_years"
            raise ValueError(msg)
        multipliers = self.cost_stress_multipliers
        if not multipliers or multipliers[0] != 1 or any(a >= b for a, b in pairwise(multipliers)):
            msg = "cost_stress_multipliers must start at 1 and be strictly ascending"
            raise ValueError(msg)
        return self
