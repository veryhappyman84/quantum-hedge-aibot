"""Environment variables cannot alter mode or enable execution."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from quantum_hedge.configuration.settings import ALLOWED_ENV_VARS, load_runtime_settings
from quantum_hedge.core.errors import ConfigurationError


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ALLOWED_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    settings = load_runtime_settings({})
    assert settings.config_dir == Path("config")
    assert settings.environment == "development"


def test_reads_allowed_variables(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("QH_CONFIG_DIR", str(tmp_path))
    monkeypatch.setenv("QH_ENVIRONMENT", "ci")
    settings = load_runtime_settings()
    assert settings.config_dir == tmp_path
    assert settings.environment == "ci"


@pytest.mark.acceptance("ST00-005")
@pytest.mark.parametrize(
    "name",
    [
        "QH_LIVE_TRADING_ENABLED",
        "QH_ORDER_SUBMISSION_ENABLED",
        "QH_MODE",
        "QH_EXECUTION__LIVE_TRADING_ENABLED",
        "qh_broker_trading_enabled",
    ],
)
def test_unknown_prefixed_variables_rejected(name: str) -> None:
    with pytest.raises(ConfigurationError, match="not permitted"):
        load_runtime_settings({name: "true"})


def test_invalid_environment_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QH_ENVIRONMENT", "production")
    with pytest.raises(ValidationError):
        load_runtime_settings()


def test_unrelated_variables_ignored() -> None:
    load_runtime_settings({"PATH": "/usr/bin", "HOME": "/root"})
