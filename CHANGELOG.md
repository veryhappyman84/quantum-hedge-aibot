# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Changed
- Stage 00 acceptance report and OPEN_ISSUES updated with actual GitHub Actions results (CI, Docker build, smoke tests passed); OI-012 and OI-013 resolved.

## [0.1.0] — Stage 00: Project Initialization (pending owner acceptance)

### Added
- Approved modular project structure (`src/quantum_hedge/*`, `config/`, `tests/*`, `docs/*`).
- Versioned YAML configuration (`config_version: 0.1.0`) for system, universe, risk,
  providers, backtesting, ranking and the five strategies, with values taken from
  Technical Specification v1.0 (consolidated revision).
- Strict Pydantic v2 schemas: unknown keys rejected, no type coercion, immutable models,
  cross-file consistency checks and a SHA-256 configuration fingerprint.
- Hardened YAML loader: SafeLoader only, duplicate keys rejected, booleans restricted to
  `true`/`false`, size and UTF-8 checks.
- `RESEARCH_ONLY` enforcement: execution and real-money flags can only be `false`;
  runtime guard `assert_research_only`; `execution_available()` always `False`.
- `QH_*` runtime settings via pydantic-settings; unknown `QH_*` variables rejected.
- Dataset provenance model and synthetic-data isolation (`TEST` context only).
- Strategy registry (metadata only) for S01–S05 including variants S02-A/B and S04-A/B/C.
- Read-only market data provider capability contract (`ProviderCapabilities`, `MarketDataProvider`).
- CLI `quantum-hedge validate-config`.
- Test suite: unit, integration, regression (spec-pinned parameters), property
  (Hypothesis) and security (no execution interfaces, secret scan, synthetic fixtures).
- Dockerfile (multi-stage, locked install, non-root), docker-compose (no network,
  read-only), `.dockerignore`.
- GitHub Actions CI: lockfile check, locked install, Ruff lint/format, mypy strict,
  pytest with coverage gate (90 %), config validation, security tests, Docker build
  and container smoke tests.
- Documentation: AGENTS.md, README.md, ROADMAP.md, OPEN_ISSUES.md, architecture
  overview, ADR-0001…0005, copy of Technical Specification v1.0, Stage 00 acceptance report.

### Notes on configuration relative to the specification
- `config_version` added to every YAML file and `mode: RESEARCH_ONLY` added to every
  strategy file (spec requires versioning; values unchanged).
- `universe.yaml` additionally lists the S02 index/industry ETFs and the S04 futures
  roots from spec sections 6 and 8, marked `UNVERIFIED`.
- `providers.yaml` and `ranking.yaml` structures were designed from spec sections 3 and 10.
