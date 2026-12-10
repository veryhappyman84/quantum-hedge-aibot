"""Runtime RESEARCH_ONLY guard (defense in depth beyond schema validation)."""

import pytest

from quantum_hedge.configuration.loader import ConfigBundle
from quantum_hedge.configuration.system import ExecutionSection, SystemConfig
from quantum_hedge.core.errors import ExecutionProhibitedError
from quantum_hedge.core.safety import (
    EXECUTION_CAPABILITIES,
    assert_research_only,
    execution_available,
)


def test_shipped_system_passes_guard(bundle: ConfigBundle) -> None:
    assert_research_only(bundle.system)


@pytest.mark.acceptance("ST00-015")
def test_execution_unavailable() -> None:
    assert execution_available() is False
    assert frozenset() == EXECUTION_CAPABILITIES


@pytest.mark.acceptance("ST00-005")
def test_guard_catches_validation_bypass(bundle: ConfigBundle) -> None:
    """``model_construct`` skips validation; the runtime guard must still fail closed."""
    forged_execution = ExecutionSection.model_construct(
        live_trading_enabled=True, order_submission_enabled=True, broker_trading_enabled=True
    )
    forged = bundle.system.model_copy(update={"execution": forged_execution})
    with pytest.raises(ExecutionProhibitedError) as info:
        assert_research_only(forged)
    message = str(info.value)
    assert "live_trading_enabled" in message
    assert "order_submission_enabled" in message
    assert "broker_trading_enabled" in message


@pytest.mark.acceptance("ST00-004")
def test_guard_catches_forged_mode(bundle: ConfigBundle) -> None:
    project = bundle.system.project.model_copy(update={"mode": "LIVE"})
    forged = bundle.system.model_copy(update={"project": project})
    with pytest.raises(ExecutionProhibitedError, match=r"project.mode"):
        assert_research_only(forged)


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("portfolio", "real_money_enabled", True),
        ("security", "fail_closed", False),
        ("security", "allow_ai_risk_modification", True),
    ],
)
def test_guard_catches_other_forgeries(
    bundle: ConfigBundle, section: str, field: str, value: bool
) -> None:
    system: SystemConfig = bundle.system
    forged_section = getattr(system, section).model_copy(update={field: value})
    forged = system.model_copy(update={section: forged_section})
    with pytest.raises(ExecutionProhibitedError, match=field):
        assert_research_only(forged)
