"""system.yaml schema: RESEARCH_ONLY contract, types and virtual NAV."""

from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.system import SystemConfig

RawLoader = Callable[[str], dict[str, Any]]


@pytest.fixture
def raw(load_raw: RawLoader) -> dict[str, Any]:
    return load_raw("system.yaml")


@pytest.mark.acceptance("ST00-001")
def test_shipped_system_yaml_is_valid(raw: dict[str, Any]) -> None:
    config = SystemConfig.model_validate(raw)
    assert config.project.name == "QUANTUM HEDGE AI"
    assert config.project.timezone == "America/New_York"
    assert config.project.storage_timezone == "UTC"


@pytest.mark.acceptance("ST00-002")
@pytest.mark.parametrize(
    "path",
    [(), ("project",), ("portfolio",), ("execution",), ("data",), ("security",)],
)
def test_unknown_keys_rejected_at_every_level(raw: dict[str, Any], path: tuple[str, ...]) -> None:
    target = raw
    for key in path:
        target = target[key]
    target["unexpected_key"] = 1
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-003")
@pytest.mark.parametrize(
    ("section", "key", "bad_value"),
    [
        ("portfolio", "initial_virtual_nav", "500000"),
        ("portfolio", "initial_virtual_nav", 500000.0),
        ("execution", "live_trading_enabled", "false"),
        ("execution", "order_submission_enabled", 0),
        ("data", "allow_synthetic_test_fixtures", "true"),
        ("project", "version", 0.1),
        ("security", "fail_closed", 1),
    ],
)
def test_invalid_types_rejected_without_coercion(
    raw: dict[str, Any], section: str, key: str, bad_value: object
) -> None:
    raw[section][key] = bad_value
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-004")
@pytest.mark.parametrize("mode", ["LIVE", "PAPER", "research_only", "", None])
def test_research_only_is_mandatory(raw: dict[str, Any], mode: object) -> None:
    raw["project"]["mode"] = mode
    with pytest.raises(ValidationError, match=r"project\.mode"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-004")
def test_mode_cannot_be_omitted(raw: dict[str, Any]) -> None:
    del raw["project"]["mode"]
    with pytest.raises(ValidationError, match="Field required"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-005")
def test_live_trading_rejected(raw: dict[str, Any]) -> None:
    raw["execution"]["live_trading_enabled"] = True
    with pytest.raises(ValidationError, match="prohibited in RESEARCH_ONLY"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-006")
def test_order_submission_rejected(raw: dict[str, Any]) -> None:
    raw["execution"]["order_submission_enabled"] = True
    with pytest.raises(ValidationError, match="prohibited in RESEARCH_ONLY"):
        SystemConfig.model_validate(raw)


@pytest.mark.parametrize(
    ("section", "key"),
    [
        ("execution", "broker_trading_enabled"),
        ("portfolio", "real_money_enabled"),
        ("data", "allow_synthetic_production_data"),
        ("security", "allow_ai_risk_modification"),
    ],
)
def test_other_prohibited_capabilities_rejected(
    raw: dict[str, Any], section: str, key: str
) -> None:
    raw[section][key] = True
    with pytest.raises(ValidationError, match="prohibited in RESEARCH_ONLY"):
        SystemConfig.model_validate(raw)


@pytest.mark.parametrize(
    ("section", "key"),
    [
        ("security", "fail_closed"),
        ("security", "audit_logging"),
        ("data", "require_data_provenance"),
    ],
)
def test_mandatory_safeguards_cannot_be_disabled(
    raw: dict[str, Any], section: str, key: str
) -> None:
    raw[section][key] = False
    with pytest.raises(ValidationError, match="mandatory"):
        SystemConfig.model_validate(raw)


@pytest.mark.parametrize("key", ["live_trading_enabled", "order_submission_enabled"])
def test_execution_flags_cannot_be_omitted(raw: dict[str, Any], key: str) -> None:
    del raw["execution"][key]
    with pytest.raises(ValidationError, match="Field required"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-007")
def test_virtual_nav_is_500k(bundle: ConfigBundle) -> None:
    assert bundle.system.portfolio.initial_virtual_nav == 500_000
    assert bundle.risk.initial_nav == 500_000


@pytest.mark.parametrize("nav", [0, -1])
def test_nav_must_be_positive(raw: dict[str, Any], nav: int) -> None:
    raw["portfolio"]["initial_virtual_nav"] = nav
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(raw)


def test_unknown_timezone_rejected(raw: dict[str, Any]) -> None:
    raw["project"]["timezone"] = "Mars/Olympus_Mons"
    with pytest.raises(ValidationError, match="unknown IANA timezone"):
        SystemConfig.model_validate(raw)


@pytest.mark.parametrize(("key", "value"), [("storage_timezone", "EST"), ("base_currency", "EUR")])
def test_storage_timezone_and_currency_fixed(raw: dict[str, Any], key: str, value: str) -> None:
    raw["project"][key] = value
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-012")
def test_config_version_must_match_project_version(raw: dict[str, Any]) -> None:
    raw["config_version"] = "0.2.0"
    with pytest.raises(ValidationError, match=r"must equal project.version"):
        SystemConfig.model_validate(raw)


@pytest.mark.acceptance("ST00-012")
@pytest.mark.parametrize("version", ["0.1", "v0.1.0", "latest", ""])
def test_config_version_must_be_semver(raw: dict[str, Any], version: str) -> None:
    raw["config_version"] = version
    with pytest.raises(ValidationError):
        SystemConfig.model_validate(raw)


def test_config_is_immutable(bundle: ConfigBundle) -> None:
    with pytest.raises(ValidationError, match="frozen"):
        bundle.system.execution.live_trading_enabled = True  # type: ignore[misc]
