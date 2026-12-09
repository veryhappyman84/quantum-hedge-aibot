"""Strict immutable base model and reusable constrained types."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, StringConstraints

ResearchMode = Literal["RESEARCH_ONLY"]
"""The only operating mode the system accepts."""


class StrictModel(BaseModel):
    """Base model: unknown fields forbidden, no type coercion, immutable instances."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        frozen=True,
        validate_default=True,
        str_strip_whitespace=False,
    )


def _require_false(value: bool) -> bool:
    if value:
        msg = "this capability is prohibited in RESEARCH_ONLY mode and must be false"
        raise ValueError(msg)
    return value


def _require_true(value: bool) -> bool:
    if not value:
        msg = "this safeguard is mandatory and must be true"
        raise ValueError(msg)
    return value


DisabledFlag = Annotated[bool, AfterValidator(_require_false)]
"""A boolean that may only ever be ``false`` (prohibited capability)."""

RequiredFlag = Annotated[bool, AfterValidator(_require_true)]
"""A boolean that may only ever be ``true`` (mandatory safeguard)."""

SemVer = Annotated[str, StringConstraints(pattern=r"^\d+\.\d+\.\d+$")]
Symbol = Annotated[str, StringConstraints(pattern=r"^[A-Z0-9][A-Z0-9.\-]{0,14}$")]
Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,63}$")]
Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
NonEmptyStr = Annotated[str, StringConstraints(min_length=1, max_length=256)]
