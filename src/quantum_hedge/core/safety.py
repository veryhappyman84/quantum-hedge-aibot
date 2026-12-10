"""Defense-in-depth guards for the RESEARCH_ONLY contract.

The configuration schema already rejects any attempt to enable execution. These
guards re-check the invariants at runtime so that an object built while
bypassing validation (for example via ``model_construct``) still fails closed.
"""

from typing import Final, Protocol

from quantum_hedge.core.errors import ExecutionProhibitedError

REQUIRED_MODE: Final = "RESEARCH_ONLY"

EXECUTION_CAPABILITIES: Final[frozenset[str]] = frozenset()
"""Execution capabilities compiled into this build. Intentionally empty."""


class _ProjectLike(Protocol):
    @property
    def mode(self) -> str: ...


class _PortfolioLike(Protocol):
    @property
    def real_money_enabled(self) -> bool: ...


class _ExecutionLike(Protocol):
    @property
    def live_trading_enabled(self) -> bool: ...
    @property
    def order_submission_enabled(self) -> bool: ...
    @property
    def broker_trading_enabled(self) -> bool: ...


class _SecurityLike(Protocol):
    @property
    def fail_closed(self) -> bool: ...
    @property
    def allow_ai_risk_modification(self) -> bool: ...


class SystemLike(Protocol):
    """Structural view of the system configuration used by the guard."""

    @property
    def project(self) -> _ProjectLike: ...
    @property
    def portfolio(self) -> _PortfolioLike: ...
    @property
    def execution(self) -> _ExecutionLike: ...
    @property
    def security(self) -> _SecurityLike: ...


def execution_available() -> bool:
    """Return whether any order-execution path exists in this build. Always ``False``."""
    return bool(EXECUTION_CAPABILITIES)


def assert_research_only(system: SystemLike) -> None:
    """Raise :class:`ExecutionProhibitedError` unless every RESEARCH_ONLY invariant holds."""
    violations: list[str] = []
    if system.project.mode != REQUIRED_MODE:
        violations.append(f"project.mode={system.project.mode!r} (must be {REQUIRED_MODE!r})")
    if system.portfolio.real_money_enabled is not False:
        violations.append("portfolio.real_money_enabled must be false")
    if system.execution.live_trading_enabled is not False:
        violations.append("execution.live_trading_enabled must be false")
    if system.execution.order_submission_enabled is not False:
        violations.append("execution.order_submission_enabled must be false")
    if system.execution.broker_trading_enabled is not False:
        violations.append("execution.broker_trading_enabled must be false")
    if system.security.fail_closed is not True:
        violations.append("security.fail_closed must be true")
    if system.security.allow_ai_risk_modification is not False:
        violations.append("security.allow_ai_risk_modification must be false")
    if execution_available():  # pragma: no cover - build invariant, empty by construction
        violations.append("execution capabilities are present in this build")
    if violations:
        raise ExecutionProhibitedError("RESEARCH_ONLY violation: " + "; ".join(violations))
