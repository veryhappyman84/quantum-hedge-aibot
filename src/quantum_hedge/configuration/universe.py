"""Schema for ``config/universe.yaml``.

All symbols are research seeds that still require instrument-registry
verification (Stage 01). Sector classifications and ticker availability change.
"""

from typing import Final, Literal

from pydantic import model_validator

from quantum_hedge.configuration.common import (
    Pair,
    VersionedConfig,
    check_distinct_pairs,
    check_unique,
)
from quantum_hedge.core.immutable import FrozenList, FrozenMap
from quantum_hedge.core.models import StrictModel, Symbol

SECTOR_NAMES: Final[frozenset[str]] = frozenset(
    {
        "technology",
        "financials",
        "energy",
        "healthcare",
        "consumer_staples",
        "consumer_discretionary",
        "industrials",
        "communication_services",
        "materials",
        "utilities",
        "real_estate",
    }
)

FuturesGroup = Literal[
    "equity", "metals", "energy", "agriculture", "softs", "treasury", "fx", "volatility", "crypto"
]


class SectorEntry(StrictModel):
    benchmark: Symbol
    seed_pairs: FrozenList[Pair]

    @model_validator(mode="after")
    def _pairs_valid(self) -> "SectorEntry":
        check_distinct_pairs(self.seed_pairs, where=f"sector {self.benchmark} seed_pairs")
        return self


class UniverseConfig(VersionedConfig):
    verification_status: Literal["UNVERIFIED"]
    market_benchmark: Literal["SPY"]
    sectors: FrozenMap[str, SectorEntry]
    index_etfs: FrozenList[Symbol]
    industry_etfs: FrozenList[Symbol]
    futures_roots: FrozenMap[FuturesGroup, FrozenList[Symbol]]

    @model_validator(mode="after")
    def _consistent(self) -> "UniverseConfig":
        names = set(self.sectors)
        if names != SECTOR_NAMES:
            missing = sorted(SECTOR_NAMES - names)
            unknown = sorted(names - SECTOR_NAMES)
            msg = (
                f"sectors must be exactly the 11 GICS sectors; missing={missing} unknown={unknown}"
            )
            raise ValueError(msg)
        benchmarks = [s.benchmark for s in self.sectors.values()]
        check_unique(benchmarks, where="sector benchmarks")
        etfs = [*benchmarks, *self.index_etfs, *self.industry_etfs]
        check_unique(etfs, where="ETF universe")
        if self.market_benchmark in etfs:
            msg = "market benchmark SPY must not appear in the comparison ETF lists (self-pair)"
            raise ValueError(msg)
        check_unique(
            [root for roots in self.futures_roots.values() for root in roots],
            where="futures roots",
        )
        return self

    def all_futures_roots(self) -> frozenset[str]:
        """Return every futures root across all groups."""
        return frozenset(root for roots in self.futures_roots.values() for root in roots)
