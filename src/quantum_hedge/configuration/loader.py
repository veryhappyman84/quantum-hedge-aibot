"""Load, validate and cross-check the complete configuration directory.

The loader fails closed: any missing file, unexpected file, schema violation,
version mismatch or cross-file inconsistency raises :class:`ConfigurationError`.
"""

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from pydantic import BaseModel, ValidationError

from quantum_hedge.configuration.backtesting import BacktestingConfig
from quantum_hedge.configuration.providers import ProvidersConfig
from quantum_hedge.configuration.ranking import RankingConfig
from quantum_hedge.configuration.risk import RiskConfig
from quantum_hedge.configuration.strategies import (
    STRATEGY_CONFIG_MODELS,
    S01EquityPairsConfig,
    S03SectorNeutralConfig,
    S04FuturesSpreadsConfig,
    StrategyConfigBase,
)
from quantum_hedge.configuration.system import SystemConfig
from quantum_hedge.configuration.universe import UniverseConfig
from quantum_hedge.configuration.yaml_loader import load_yaml_file
from quantum_hedge.core.errors import ConfigurationError
from quantum_hedge.core.safety import assert_research_only
from quantum_hedge.strategies.registry import STRATEGY_REGISTRY

CORE_FILES: Final[Mapping[str, type[BaseModel]]] = {
    "system.yaml": SystemConfig,
    "universe.yaml": UniverseConfig,
    "risk.yaml": RiskConfig,
    "providers.yaml": ProvidersConfig,
    "backtesting.yaml": BacktestingConfig,
    "ranking.yaml": RankingConfig,
}


@dataclass(frozen=True, slots=True)
class ConfigBundle:
    """Validated, immutable view of every configuration file."""

    system: SystemConfig
    universe: UniverseConfig
    risk: RiskConfig
    providers: ProvidersConfig
    backtesting: BacktestingConfig
    ranking: RankingConfig
    strategies: Mapping[str, StrategyConfigBase]
    fingerprint: str
    """SHA-256 over every file's relative path and bytes, for audit and reproducibility."""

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


def _discover_yaml(config_dir: Path) -> set[str]:
    found: set[str] = set()
    for path in config_dir.rglob("*"):
        if path.is_file() and path.suffix in {".yaml", ".yml"}:
            found.add(path.relative_to(config_dir).as_posix())
    return found


def _fingerprint(config_dir: Path, files: frozenset[str]) -> str:
    digest = hashlib.sha256()
    for rel in sorted(files):
        digest.update(rel.encode("utf-8") + b"\0")
        digest.update((config_dir / rel).read_bytes() + b"\0")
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

    holding = [
        cfg.max_holding_sessions
        for cfg in bundle.strategies.values()
        if isinstance(cfg, S01EquityPairsConfig | S03SectorNeutralConfig)
    ]
    if holding and bundle.backtesting.embargo_sessions < max(holding):
        errors.append(
            f"backtesting embargo_sessions ({bundle.backtesting.embargo_sessions}) must cover "
            f"the maximum holding horizon ({max(holding)} sessions)"
        )

    unknown_profiles = sorted(
        key
        for key in [*bundle.ranking.profiles, *(p.profile for p in bundle.ranking.pending_profiles)]
        if key[:3] not in STRATEGY_REGISTRY
    )
    if unknown_profiles:
        errors.append(f"ranking profiles reference unregistered strategies: {unknown_profiles}")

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
    config_dir = config_dir.resolve()
    if not config_dir.is_dir():
        raise ConfigurationError(f"configuration directory not found: {config_dir}")

    required = expected_files()
    present = _discover_yaml(config_dir)
    missing = sorted(required - present)
    unexpected = sorted(present - required)
    if missing:
        raise ConfigurationError(f"missing configuration files: {missing}")
    if unexpected:
        raise ConfigurationError(f"unexpected configuration files (fail closed): {unexpected}")

    core: dict[str, BaseModel] = {
        name: validate_model(model, load_yaml_file(config_dir / name), source=name)
        for name, model in CORE_FILES.items()
    }

    strategies: dict[str, StrategyConfigBase] = {}
    for sid, definition in STRATEGY_REGISTRY.items():
        model = STRATEGY_CONFIG_MODELS[sid]
        data = load_yaml_file(config_dir / definition.config_file)
        strategies[sid] = validate_model(model, data, source=definition.config_file)

    system = core["system.yaml"]
    universe = core["universe.yaml"]
    risk = core["risk.yaml"]
    providers = core["providers.yaml"]
    backtesting = core["backtesting.yaml"]
    ranking = core["ranking.yaml"]
    assert isinstance(system, SystemConfig)  # noqa: S101 - narrowing for type checker
    assert isinstance(universe, UniverseConfig)  # noqa: S101
    assert isinstance(risk, RiskConfig)  # noqa: S101
    assert isinstance(providers, ProvidersConfig)  # noqa: S101
    assert isinstance(backtesting, BacktestingConfig)  # noqa: S101
    assert isinstance(ranking, RankingConfig)  # noqa: S101

    bundle = ConfigBundle(
        system=system,
        universe=universe,
        risk=risk,
        providers=providers,
        backtesting=backtesting,
        ranking=ranking,
        strategies=dict(strategies),
        fingerprint=_fingerprint(config_dir, required),
    )
    _cross_validate(bundle)
    assert_research_only(bundle.system)
    return bundle
