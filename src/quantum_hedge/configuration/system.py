"""Schema for ``config/system.yaml``."""

from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import field_validator, model_validator

from quantum_hedge.configuration.common import PositiveInt, VersionedConfig
from quantum_hedge.core.models import (
    DisabledFlag,
    NonEmptyStr,
    RequiredFlag,
    ResearchMode,
    SemVer,
    StrictModel,
)


class ProjectSection(StrictModel):
    name: NonEmptyStr
    version: SemVer
    mode: ResearchMode
    timezone: NonEmptyStr
    storage_timezone: Literal["UTC"]
    base_currency: Literal["USD"]

    @field_validator("timezone")
    @classmethod
    def _valid_iana_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            msg = f"unknown IANA timezone {value!r}"
            raise ValueError(msg) from exc
        return value


class PortfolioSection(StrictModel):
    initial_virtual_nav: PositiveInt
    real_money_enabled: DisabledFlag


class ExecutionSection(StrictModel):
    live_trading_enabled: DisabledFlag
    order_submission_enabled: DisabledFlag
    broker_trading_enabled: DisabledFlag


class DataSection(StrictModel):
    allow_synthetic_test_fixtures: bool
    allow_synthetic_production_data: DisabledFlag
    require_data_provenance: RequiredFlag


class SecuritySection(StrictModel):
    fail_closed: RequiredFlag
    audit_logging: RequiredFlag
    allow_ai_risk_modification: DisabledFlag


class SystemConfig(VersionedConfig):
    project: ProjectSection
    portfolio: PortfolioSection
    execution: ExecutionSection
    data: DataSection
    security: SecuritySection

    @model_validator(mode="after")
    def _version_matches_project(self) -> "SystemConfig":
        if self.config_version != self.project.version:
            msg = (
                f"config_version {self.config_version} must equal "
                f"project.version {self.project.version}"
            )
            raise ValueError(msg)
        return self
