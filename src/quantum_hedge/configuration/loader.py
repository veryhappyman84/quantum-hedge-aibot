"""Load, validate and cross-check the complete configuration directory.

The loader fails closed: any missing file, unexpected file, symbolic link, path
outside the configuration directory, schema violation, version mismatch or
cross-file inconsistency raises :class:`ConfigurationError`.

Integrity (AUD-002): every file is read exactly once into an immutable byte
snapshot. The same bytes are parsed, validated and hashed, so the fingerprint
always describes exactly what was validated, even if files change on disk
concurrently.

Immutability (AUD-001): every validated model is deeply immutable (tuples and
:class:`~quantum_hedge.core.immutable.FrozenDict`), and the bundle's strategy
mapping is a ``FrozenDict``.
"""

import hashlib
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Final

from pydantic import BaseModel, ValidationError

from quantum_hedge.configuration.backtesting import BacktestingConfig
from quantum_hedge.configuration.providers import ProvidersConfig
from quantum_hedge.configuration.ranking import RankingConfig
from quantum_hedge.configuration.risk import RiskConfig
from quantum_hedge.configuration.strategies import (
    STRATEGY_CONFIG_MODELS,
    S04FuturesSpreadsConfig,
    StrategyConfigBase,
)
from quantum_hedge.configuration.system import SystemConfig
from quantum_hedge.configuration.universe import UniverseConfig
from quantum_hedge.configuration.yaml_loader import open_directory, parse_yaml_bytes, read_relative
from quantum_hedge.core.errors import ConfigurationError
from quantum_hedge.core.immutable import FrozenDict
from quantum_hedge.core.safety import assert_research_only
from quantum_hedge.strategies.registry import STRATEGY_REGISTRY

CORE_FILES: Final[Mapping[str, type[BaseModel]]] = MappingProxyType(
    {
        "system.yaml": SystemConfig,
        "universe.yaml": UniverseConfig,
        "risk.yaml": RiskConfig,
        "providers.yaml": ProvidersConfig,
        "backtesting.yaml": BacktestingConfig,
        "ranking.yaml": RankingConfig,
    }
)

HOLDING_HORIZON_FIELD: Final = "max_holding_sessions"
"""Strategy configs that declare this field are covered by the embargo check (AUD-014)."""


@dataclass(frozen=True, slots=True)
class ConfigBundle:
    """Validated, deeply immutable view of every configuration file."""

    system: SystemConfig
    universe: UniverseConfig
    risk: RiskConfig
    providers: ProvidersConfig
    backtesting: BacktestingConfig
    ranking: RankingConfig
    strategies: FrozenDict[str, StrategyConfigBase]
    fingerprint: str
    """SHA-256 over every file's relative path and the exact bytes that were validated."""

    @property
    def version(self) -> str:
        return self.system.config_version


def expected_files() -> frozenset[str]:
    """Relative paths of every configuration file the loader requires."""
    strategy_files = {d.config_file for d in STRATEGY_REGISTRY.values()}
    return frozenset(CORE_FILES) | frozenset(strategy_files)


def _format_validation_error(source: str, exc: ValidationError) -> str:
    lines = [f"{source}: {exc.error_count()} validation error(s)"]
    for error in exc.errors(include_url=False):
        location = ".".join(str(part) for part in error["loc"]) or "<root>"
        lines.append(f"  - {location}: {error['msg']}")
    return "\n".join(lines)


def validate_model[ModelT: BaseModel](model: type[ModelT], data: object, *, source: str) -> ModelT:
    """Validate ``data`` against ``model`` and convert errors to :class:`ConfigurationError`."""
    try:
        return model.model_validate(data)
    except ValidationError as exc:
        raise ConfigurationError(_format_validation_error(source, exc)) from exc


def _discover(config_dir: Path) -> set[str]:
    """List YAML files; reject symbolic links anywhere inside the directory."""
    found: set[str] = set()
    for path in config_dir.rglob("*"):
        if path.is_symlink():
            rel = path.relative_to(config_dir).as_posix()
            raise ConfigurationError(f"symbolic links are not permitted in configuration: {rel}")
        if path.is_file() and path.suffix in {".yaml", ".yml"}:
            found.add(path.relative_to(config_dir).as_posix())
    return found


def _safe_path(config_dir: Path, relative: str) -> Path:
    """Resolve ``relative`` inside ``config_dir``; reject traversal outside it."""
    candidate = (config_dir / relative).resolve()
    if not candidate.is_relative_to(config_dir):
        raise ConfigurationError(f"configuration path escapes the config directory: {relative}")
    return candidate


def read_snapshot(config_dir: Path, files: frozenset[str]) -> Mapping[str, bytes]:
    """Read each file exactly once into an immutable mapping of relative path to bytes.

    Files are opened relative to a single directory descriptor with ``O_NOFOLLOW`` at
    every component (AUD-002-R1), so a file or directory swapped for a symbolic link
    after discovery is refused rather than followed.
    """
    for rel in files:
        _safe_path(config_dir, rel)
    dir_fd = open_directory(config_dir)
    try:
        return FrozenDict({rel: read_relative(dir_fd, rel) for rel in sorted(files)})
    finally:
        os.close(dir_fd)


def fingerprint_snapshot(snapshot: Mapping[str, bytes]) -> str:
    """Deterministic SHA-256 over sorted relative paths and their exact bytes."""
    digest = hashlib.sha256()
    for rel in sorted(snapshot):
        digest.update(rel.encode("utf-8") + b"\0")
        digest.update(snapshot[rel] + b"\0")
    return digest.hexdigest()


def _cross_validate(bundle: ConfigBundle) -> None:
    errors: list[str] = []
    version = bundle.system.config_version
    versioned: dict[str, str] = {
        "universe.yaml": bundle.universe.config_version,
        "risk.yaml": bundle.risk.config_version,
        "providers.yaml": bundle.providers.config_version,
        "backtesting.yaml": bundle.backtesting.config_version,
        "ranking.yaml": bundle.ranking.config_version,
    }
    versioned |= {
        STRATEGY_REGISTRY[sid].config_file: cfg.config_version
        for sid, cfg in bundle.strategies.items()
    }
    errors.extend(
        f"{name}: config_version {v} differs from system config_version {version}"
        for name, v in sorted(versioned.items())
        if v != version
    )

    if bundle.risk.initial_nav != bundle.system.portfolio.initial_virtual_nav:
        errors.append("risk.yaml initial_nav must equal system.yaml portfolio.initial_virtual_nav")

    # AUD-014: every strategy that declares a holding horizon is covered automatically.
    # S02, S04 and S05 declare none in the approved spec; their horizons are added (with
    # owner approval) when those strategies are implemented, and are then enforced here.
    holding = {
        sid: int(getattr(cfg, HOLDING_HORIZON_FIELD))
        for sid, cfg in bundle.strategies.items()
        if hasattr(cfg, HOLDING_HORIZON_FIELD)
    }
    if holding and bundle.backtesting.embargo_sessions < max(holding.values()):
        errors.append(
            f"backtesting embargo_sessions ({bundle.backtesting.embargo_sessions}) must cover "
            f"the maximum holding horizon ({max(holding.values())} sessions)"
        )

    # AUD-005: complete identifiers, not prefixes.
    for key in [*bundle.ranking.profiles, *(p.profile for p in bundle.ranking.pending_profiles)]:
        base, _, suffix = key.partition("-")
        definition = STRATEGY_REGISTRY.get(base)
        if definition is None:
            errors.append(f"ranking profile {key} references unregistered strategy {base}")
            continue
        if len(suffix) == 1 and suffix.isupper():
            variants = {v.variant_id for v in definition.variants}
            if key not in variants:
                errors.append(f"ranking profile {key} is not a registered variant of {base}")

    s04 = bundle.strategies.get("S04")
    if isinstance(s04, S04FuturesSpreadsConfig):
        missing_roots = sorted(s04.referenced_roots() - bundle.universe.all_futures_roots())
        if missing_roots:
            errors.append(
                f"S04 references futures roots absent from universe.yaml: {missing_roots}"
            )

    if errors:
        raise ConfigurationError("cross-file validation failed:\n  - " + "\n  - ".join(errors))


def load_config_bundle(config_dir: Path) -> ConfigBundle:
    """Load and fully validate the configuration directory."""
    if config_dir.is_symlink():
        raise ConfigurationError(
            f"configuration directory must not be a symbolic link: {config_dir}"
        )
    config_dir = config_dir.resolve()
    if not config_dir.is_dir():
        raise ConfigurationError(f"configuration directory not found: {config_dir}")

    required = expected_files()
    present = _discover(config_dir)
    missing = sorted(required - present)
    unexpected = sorted(present - required)
    if missing:
        raise ConfigurationError(f"missing configuration files: {missing}")
    if unexpected:
        raise ConfigurationError(f"unexpected configuration files (fail closed): {unexpected}")

    snapshot = read_snapshot(config_dir, required)
    fingerprint = fingerprint_snapshot(snapshot)

    def _validate[ModelT: BaseModel](model: type[ModelT], rel: str) -> ModelT:
        return validate_model(model, parse_yaml_bytes(snapshot[rel], source=rel), source=rel)

    strategies = FrozenDict(
        {
            sid: _validate(STRATEGY_CONFIG_MODELS[sid], definition.config_file)
            for sid, definition in STRATEGY_REGISTRY.items()
        }
    )
    bundle = ConfigBundle(
        system=_validate(SystemConfig, "system.yaml"),
        universe=_validate(UniverseConfig, "universe.yaml"),
        risk=_validate(RiskConfig, "risk.yaml"),
        providers=_validate(ProvidersConfig, "providers.yaml"),
        backtesting=_validate(BacktestingConfig, "backtesting.yaml"),
        ranking=_validate(RankingConfig, "ranking.yaml"),
        strategies=strategies,
        fingerprint=fingerprint,
    )
    _cross_validate(bundle)
    assert_research_only(bundle.system)
    return bundle
