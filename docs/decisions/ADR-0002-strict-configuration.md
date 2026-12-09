# ADR-0002: Strict, versioned, fail-closed configuration

**Status:** Accepted (Stage 00) · **Date:** 2026-12-09

## Decision
* Pydantic v2 models with `extra="forbid"`, `strict=True`, `frozen=True`.
* Literal string types instead of Enums for config fields (strict mode accepts plain strings for `Literal`).
* Every YAML file has `config_version` (SemVer) equal to `project.version`; mismatches fail.
* The loader requires exactly the expected files; unknown files fail closed.
* Cross-file rules: NAV consistency, embargo covers holding horizon, S04 roots exist in universe, ranking profiles reference registered strategies.
* A SHA-256 fingerprint over file paths and bytes identifies each configuration for audit and reproducibility.
* Percent-suffixed values are percentage points (spec section 2).
* Spec values are pinned by regression tests; changing them requires owner approval.

## Consequences
Configuration errors surface at startup with file and field locations. Adding a new
parameter requires a schema change, which is intentional.
