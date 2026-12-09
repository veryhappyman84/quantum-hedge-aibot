"""Schema for ``config/ranking.yaml``.

Weights are preliminary research parameters expressed in percent and must sum to
100 per profile. Missing component scores are never renormalised away.
"""

from typing import Annotated, Final, Literal

from pydantic import Field, StringConstraints, model_validator

from quantum_hedge.configuration.common import VersionedConfig, check_unique
from quantum_hedge.core.models import NonEmptyStr, RequiredFlag, StrictModel

RANKING_COMPONENTS: Final[tuple[str, ...]] = (
    "statistical_quality",
    "stability",
    "signal_strength",
    "liquidity_costs",
    "out_of_sample",
    "regime",
    "fundamental_basis",
)

ProfileKey = Annotated[str, StringConstraints(pattern=r"^S0[1-9](-[A-Z]|-[a-z_]+)?$")]
Weight = Annotated[int, Field(ge=0, le=100)]


class ScoreTiers(StrictModel):
    exceptional: Annotated[int, Field(ge=0, le=100)]
    high: Annotated[int, Field(ge=0, le=100)]
    qualified: Annotated[int, Field(ge=0, le=100)]
    watch: Annotated[int, Field(ge=0, le=100)]

    @model_validator(mode="after")
    def _descending(self) -> "ScoreTiers":
        if not self.exceptional > self.high > self.qualified > self.watch:
            msg = "score tiers must be strictly descending"
            raise ValueError(msg)
        return self


class PendingProfile(StrictModel):
    profile: ProfileKey
    status: Literal["PENDING_OWNER_APPROVAL"]
    note: NonEmptyStr


class RankingConfig(VersionedConfig):
    components: list[str]
    profiles: dict[ProfileKey, list[Weight]]
    pending_profiles: list[PendingProfile]
    tiers: ScoreTiers
    missing_score_policy: Literal["EXPLICIT_NULL_NO_RENORMALIZATION"]
    hard_filters_override_score: RequiredFlag

    @model_validator(mode="after")
    def _weights_valid(self) -> "RankingConfig":
        if tuple(self.components) != RANKING_COMPONENTS:
            msg = f"components must be exactly {list(RANKING_COMPONENTS)} in order"
            raise ValueError(msg)
        for key, weights in self.profiles.items():
            if len(weights) != len(RANKING_COMPONENTS):
                msg = f"profile {key}: expected {len(RANKING_COMPONENTS)} weights"
                raise ValueError(msg)
            if sum(weights) != 100:
                msg = f"profile {key}: weights must sum to 100, got {sum(weights)}"
                raise ValueError(msg)
        pending = [p.profile for p in self.pending_profiles]
        check_unique(pending, where="pending profiles")
        overlap = sorted(set(pending) & set(self.profiles))
        if overlap:
            msg = f"profiles cannot be both active and pending: {overlap}"
            raise ValueError(msg)
        return self
