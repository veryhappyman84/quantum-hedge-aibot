"""Shared configuration types and validators."""

from collections.abc import Sequence
from itertools import pairwise
from typing import Annotated

from pydantic import Field

from quantum_hedge.core.immutable import TupleInput
from quantum_hedge.core.models import SemVer, StrictModel, Symbol

PositiveInt = Annotated[int, Field(gt=0)]
NonNegativeInt = Annotated[int, Field(ge=0)]
PositiveFloat = Annotated[float, Field(gt=0)]
NonNegativeFloat = Annotated[float, Field(ge=0)]
OpenUnitFloat = Annotated[float, Field(gt=0, lt=1)]
"""A value strictly between 0 and 1 (p-values, confidence levels, R-squared thresholds)."""
UnitFloat = Annotated[float, Field(gt=0, le=1)]
"""A value in (0, 1] (correlations thresholds, weights, percentiles)."""
PercentPoints = Annotated[float, Field(gt=0, le=100)]
"""Percentage points: 0.25 means 0.25 %."""

Pair = Annotated[tuple[Symbol, Symbol], TupleInput]
"""An ordered pair of symbols, stored as an immutable 2-tuple."""


class VersionedConfig(StrictModel):
    """Every configuration file declares its own semantic version."""

    config_version: SemVer


def check_distinct_pairs(pairs: Sequence[Sequence[str]], *, where: str) -> None:
    """Reject self-pairs and duplicate pairs (order-insensitive)."""
    seen: set[frozenset[str]] = set()
    for first, second in pairs:
        if first == second:
            msg = f"{where}: self-pair {first}/{second} is not allowed"
            raise ValueError(msg)
        key = frozenset((first, second))
        if key in seen:
            msg = f"{where}: duplicate pair {first}/{second}"
            raise ValueError(msg)
        seen.add(key)


def check_unique(values: Sequence[str], *, where: str) -> None:
    """Reject duplicated entries in a list."""
    duplicates = sorted({v for v in values if values.count(v) > 1})
    if duplicates:
        msg = f"{where}: duplicate entries {duplicates}"
        raise ValueError(msg)


def check_z_thresholds(
    *,
    exit_z: float,
    entry_z: float,
    invalidation_z: float,
    watch_z: float | None = None,
) -> None:
    """Require 0 < exit < [watch <] entry < invalidation."""
    chain = [exit_z, *([watch_z] if watch_z is not None else []), entry_z, invalidation_z]
    if chain[0] <= 0 or any(a >= b for a, b in pairwise(chain)):
        msg = (
            "z-score thresholds must satisfy 0 < exit_z < [watch_z <] entry_z < invalidation_z; "
            f"got {chain}"
        )
        raise ValueError(msg)


def check_window_list(windows: Sequence[int], *, where: str) -> None:
    """Windows must be positive, unique and strictly ascending."""
    if not windows:
        msg = f"{where}: at least one window is required"
        raise ValueError(msg)
    if any(w <= 0 for w in windows) or any(a >= b for a, b in pairwise(windows)):
        msg = f"{where}: windows must be positive and strictly ascending, got {windows}"
        raise ValueError(msg)
