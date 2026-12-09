"""Full configuration directory loading, cross-file checks and the CLI."""

import dataclasses
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from quantum_hedge.cli import EXIT_CONFIG_ERROR, EXIT_OK, main
from quantum_hedge.configuration.loader import (
    ConfigBundle,
    _cross_validate,
    expected_files,
    load_config_bundle,
)
from quantum_hedge.core.errors import ConfigurationError
from quantum_hedge.core.immutable import FrozenDict
from tests.conftest import ConfigEditor


@pytest.mark.acceptance("ST00-001")
def test_shipped_bundle_loads(bundle: ConfigBundle) -> None:
    assert bundle.system.project.mode == "RESEARCH_ONLY"
    assert set(bundle.strategies) == {"S01", "S02", "S03", "S04", "S05"}
    assert len(bundle.fingerprint) == 64


@pytest.mark.acceptance("ST00-008")
def test_every_registered_strategy_has_matching_config(bundle: ConfigBundle) -> None:
    for sid, config in bundle.strategies.items():
        assert config.strategy_id == sid
        assert config.mode == "RESEARCH_ONLY"


@pytest.mark.acceptance("ST00-012")
def test_all_files_share_one_config_version(bundle: ConfigBundle) -> None:
    versions = {
        bundle.system.config_version,
        bundle.universe.config_version,
        bundle.risk.config_version,
        bundle.providers.config_version,
        bundle.backtesting.config_version,
        bundle.ranking.config_version,
        *(s.config_version for s in bundle.strategies.values()),
    }
    assert versions == {"0.1.0"}
    assert bundle.version == bundle.system.project.version


@pytest.mark.acceptance("ST00-012")
def test_fingerprint_is_deterministic_and_content_sensitive(
    config_copy: Path, edit_config: ConfigEditor, bundle: ConfigBundle
) -> None:
    assert load_config_bundle(config_copy).fingerprint == bundle.fingerprint

    def tweak(data: dict[str, Any]) -> None:
        data["random_seed"] = 43

    edit_config("backtesting.yaml", tweak)
    assert load_config_bundle(config_copy).fingerprint != bundle.fingerprint


@pytest.mark.acceptance("ST00-002")
@pytest.mark.parametrize("relative", sorted(expected_files()))
def test_unknown_key_in_any_file_fails_whole_load(
    config_copy: Path, edit_config: ConfigEditor, relative: str
) -> None:
    edit_config(relative, lambda data: data.update({"unknown_override": True}))
    with pytest.raises(ConfigurationError, match=f"(?s){relative}.*unknown_override"):
        load_config_bundle(config_copy)


@pytest.mark.acceptance("ST00-005")
def test_live_trading_in_file_fails_load(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("system.yaml", lambda d: d["execution"].update(live_trading_enabled=True))
    with pytest.raises(ConfigurationError, match=r"live_trading_enabled.*prohibited"):
        load_config_bundle(config_copy)


@pytest.mark.acceptance("ST00-006")
def test_order_submission_in_file_fails_load(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("system.yaml", lambda d: d["execution"].update(order_submission_enabled=True))
    with pytest.raises(ConfigurationError, match=r"order_submission_enabled.*prohibited"):
        load_config_bundle(config_copy)


@pytest.mark.acceptance("ST00-005")
def test_yaml11_yes_cannot_enable_trading(config_copy: Path) -> None:
    path = config_copy / "system.yaml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            "live_trading_enabled: false", "live_trading_enabled: yes"
        ),
        encoding="utf-8",
    )
    with pytest.raises(ConfigurationError, match="live_trading_enabled"):
        load_config_bundle(config_copy)


def test_duplicate_key_override_attempt_fails(config_copy: Path) -> None:
    path = config_copy / "system.yaml"
    text = path.read_text(encoding="utf-8").replace(
        "  live_trading_enabled: false\n",
        "  live_trading_enabled: false\n  live_trading_enabled: true\n",
    )
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ConfigurationError, match="duplicate key"):
        load_config_bundle(config_copy)


def test_missing_file_fails(config_copy: Path) -> None:
    (config_copy / "risk.yaml").unlink()
    with pytest.raises(ConfigurationError, match=r"missing configuration files: \['risk.yaml'\]"):
        load_config_bundle(config_copy)


def test_missing_strategy_file_fails(config_copy: Path) -> None:
    (config_copy / "strategies" / "s03_sector_neutral.yaml").unlink()
    with pytest.raises(ConfigurationError, match=r"s03_sector_neutral.yaml"):
        load_config_bundle(config_copy)


def test_unexpected_file_fails_closed(config_copy: Path) -> None:
    (config_copy / "override.yaml").write_text("execution: {}\n", encoding="utf-8")
    with pytest.raises(ConfigurationError, match="unexpected configuration files"):
        load_config_bundle(config_copy)


def test_missing_directory_fails(tmp_path: Path) -> None:
    with pytest.raises(ConfigurationError, match="directory not found"):
        load_config_bundle(tmp_path / "nope")


@pytest.mark.acceptance("ST00-012")
def test_version_mismatch_across_files_fails(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("strategies/s02_spy_versus.yaml", lambda d: d.update(config_version="0.0.9"))
    with pytest.raises(ConfigurationError, match=r"s02_spy_versus.yaml: config_version 0.0.9"):
        load_config_bundle(config_copy)


@pytest.mark.acceptance("ST00-007")
def test_nav_mismatch_between_files_fails(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("risk.yaml", lambda d: d.update(initial_nav=1_000_000))
    with pytest.raises(ConfigurationError, match="initial_nav must equal"):
        load_config_bundle(config_copy)


def test_embargo_must_cover_holding_horizon(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("backtesting.yaml", lambda d: d.update(embargo_sessions=5))
    with pytest.raises(ConfigurationError, match="embargo_sessions"):
        load_config_bundle(config_copy)


def test_s04_roots_must_exist_in_universe(config_copy: Path, edit_config: ConfigEditor) -> None:
    edit_config("universe.yaml", lambda d: d["futures_roots"].update(softs=["CT"]))
    with pytest.raises(ConfigurationError, match=r"S04 references futures roots.*'CC'"):
        load_config_bundle(config_copy)


def test_ranking_profiles_must_reference_registered_strategies(
    config_copy: Path, edit_config: ConfigEditor
) -> None:
    edit_config("ranking.yaml", lambda d: d["profiles"].update({"S09": [100, 0, 0, 0, 0, 0, 0]}))
    with pytest.raises(ConfigurationError, match="unapproved ranking profiles"):
        load_config_bundle(config_copy)


def test_cross_check_rejects_unregistered_profiles_even_if_schema_bypassed(
    bundle: ConfigBundle,
) -> None:
    """Defense in depth (AUD-005): exact identifiers are re-checked against the registry."""
    forged_ranking = bundle.ranking.model_copy(
        update={"profiles": FrozenDict({**bundle.ranking.profiles, "S09": (100,), "S01-Z": (100,)})}
    )
    with pytest.raises(ConfigurationError) as info:
        _cross_validate(dataclasses.replace(bundle, ranking=forged_ranking))
    assert "unregistered strategy S09" in str(info.value)
    assert "S01-Z is not a registered variant" in str(info.value)


@dataclasses.dataclass(frozen=True)
class _FutureStrategy:
    """Stand-in for a later strategy config that declares a holding horizon."""

    config_version: str = "0.1.0"
    max_holding_sessions: int = 45


def test_embargo_covers_every_strategy_with_a_holding_horizon(bundle: ConfigBundle) -> None:
    """AUD-014: the check is generic, not limited to S01/S03."""
    strategies = FrozenDict({**bundle.strategies, "S05": _FutureStrategy()})
    with pytest.raises(ConfigurationError, match=r"maximum holding horizon \(45 sessions\)"):
        _cross_validate(dataclasses.replace(bundle, strategies=strategies))  # type: ignore[arg-type]


def test_strategies_without_holding_horizon_are_documented_exceptions(bundle: ConfigBundle) -> None:
    declaring = sorted(
        s for s, c in bundle.strategies.items() if hasattr(c, "max_holding_sessions")
    )
    assert declaring == ["S01", "S03"]  # S02/S04/S05 deferred: see OPEN_ISSUES OI-024


# ------------------------------------------------------------------ CLI


def test_cli_validate_config_success(config_dir: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate-config", "--config-dir", str(config_dir)]) == EXIT_OK
    summary = json.loads(capsys.readouterr().out)
    assert summary["status"] == "OK"
    assert summary["mode"] == "RESEARCH_ONLY"
    assert summary["initial_virtual_nav"] == 500_000
    assert summary["execution_available"] is False
    for flag in (
        "live_trading_enabled",
        "order_submission_enabled",
        "broker_trading_enabled",
        "real_money_enabled",
    ):
        assert summary[flag] is False
    assert [s["strategy_id"] for s in summary["strategies"]] == ["S01", "S02", "S03", "S04", "S05"]


def test_cli_uses_env_config_dir(
    config_copy: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("QH_CONFIG_DIR", str(config_copy))
    assert main(["validate-config"]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["status"] == "OK"


def test_cli_reports_config_error(
    config_copy: Path, edit_config: ConfigEditor, capsys: pytest.CaptureFixture[str]
) -> None:
    edit_config("system.yaml", lambda d: d["execution"].update(order_submission_enabled=True))
    assert main(["validate-config", "--config-dir", str(config_copy)]) == EXIT_CONFIG_ERROR
    error = json.loads(capsys.readouterr().err)
    assert error["status"] == "ERROR"
    assert "order_submission_enabled" in error["error"]


def test_cli_rejects_forbidden_env(
    config_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("QH_LIVE_TRADING_ENABLED", "true")
    assert main(["validate-config", "--config-dir", str(config_dir)]) == EXIT_CONFIG_ERROR
    assert "not permitted" in capsys.readouterr().err


def test_shipped_config_dir_is_complete(config_dir: Path, tmp_path: Path) -> None:
    """Copying exactly the expected files reproduces a loadable configuration."""
    target = tmp_path / "minimal"
    for relative in expected_files():
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(config_dir / relative, destination)
    load_config_bundle(target)
