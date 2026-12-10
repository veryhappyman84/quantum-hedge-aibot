"""Runtime settings from ``QH_``-prefixed environment variables (AUD-004).

Environment variables can only select *where* configuration lives and how the
process logs. They can never change the operating mode or enable execution.

Rules (fail closed):

* One immutable snapshot of the environment is taken; validation and
  construction both use that snapshot only. ``RuntimeSettings`` never reads the
  process environment by itself.
* Variable names are matched case-insensitively. Two variables that differ only
  in case (e.g. ``QH_CONFIG_DIR`` and ``qh_config_dir``) are rejected as ambiguous.
* Any unknown ``QH_*`` variable is rejected, which also blocks attempts such as
  ``QH_LIVE_TRADING_ENABLED=true``.
"""

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Final, Literal

from pydantic_settings import BaseSettings, PydanticBaseSettingsSource, SettingsConfigDict

from quantum_hedge.core.errors import ConfigurationError

ENV_PREFIX: Final = "QH_"


class RuntimeSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX, extra="forbid", frozen=True)

    config_dir: Path = Path("config")
    environment: Literal["development", "test", "ci", "container"] = "development"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        """Only explicit init values: the environment is read once by ``load_runtime_settings``."""
        return (init_settings,)


ALLOWED_ENV_VARS: Final[frozenset[str]] = frozenset(
    ENV_PREFIX + name.upper() for name in RuntimeSettings.model_fields
)


def load_runtime_settings(environ: Mapping[str, str] | None = None) -> RuntimeSettings:
    """Validate ``QH_*`` variables from one snapshot and build :class:`RuntimeSettings`."""
    snapshot: dict[str, str] = dict(os.environ if environ is None else environ)
    prefixed = {k: v for k, v in snapshot.items() if k.upper().startswith(ENV_PREFIX)}

    by_upper: dict[str, list[str]] = {}
    for key in prefixed:
        by_upper.setdefault(key.upper(), []).append(key)
    ambiguous = sorted(k for names in by_upper.values() if len(names) > 1 for k in names)
    if ambiguous:
        raise ConfigurationError(
            f"ambiguous {ENV_PREFIX}* environment variables differing only in case: {ambiguous}"
        )

    unknown = sorted(k for k in prefixed if k.upper() not in ALLOWED_ENV_VARS)
    if unknown:
        raise ConfigurationError(
            f"unknown {ENV_PREFIX}* environment variables are not permitted: {unknown}; "
            f"allowed: {sorted(ALLOWED_ENV_VARS)}"
        )

    values = {
        key.upper().removeprefix(ENV_PREFIX).lower(): value for key, value in prefixed.items()
    }
    return RuntimeSettings(**values)  # type: ignore[arg-type]
