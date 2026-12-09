"""Runtime settings from ``QH_``-prefixed environment variables.

Environment variables can only select *where* configuration lives and how the
process logs. They can never change the operating mode or enable execution:
any unknown ``QH_`` variable is rejected (fail closed), which also blocks
attempts such as ``QH_LIVE_TRADING_ENABLED=true``.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Final, Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

from quantum_hedge.core.errors import ConfigurationError

ENV_PREFIX: Final = "QH_"


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="forbid", frozen=True)

    config_dir: Path = Path("config")
    environment: Literal["development", "test", "ci", "container"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"


ALLOWED_ENV_VARS: Final[frozenset[str]] = frozenset(
    ENV_PREFIX + name.upper() for name in RuntimeSettings.model_fields
)


def load_runtime_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """Validate ``QH_*`` variables and build :class:`RuntimeSettings`."""
    env = os.environ if environ is None else environ
    unknown = sorted(
        k for k in env if k.upper().startswith(ENV_PREFIX) and k.upper() not in ALLOWED_ENV_VARS
    )
    if unknown:
        raise ConfigurationError(
            f"unknown {ENV_PREFIX}* environment variables are not permitted: {unknown}; "
            f"allowed: {sorted(ALLOWED_ENV_VARS)}"
        )
    return RuntimeSettings()
