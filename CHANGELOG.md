# Changelog

All notable changes are documented here. Format: [Keep a Changelog](https://keepachangelog.com/);
versions follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Stage 00 closure documentation (acceptance report, README, ROADMAP, OPEN_ISSUES).

## [0.1.0] — 2026-12-09 — Stage 00 closed

Independent final audit of `233bdb4`: PASS. Merged via PR #1 (merge commit `e29dc86`);
post-merge CI run 48465122260 successful. Includes Stage 00, 00.1 and 00.2 below.

### Security — Stage 00.2 final audit corrections
- AUD-001-R1: `FrozenDict` backing store is a `MappingProxyType` over a private copy;
  values deep-frozen; `copy`/`deepcopy` return the same immutable object; the strategy
  registry is a `FrozenDict`.
- AUD-002-R1: race-free configuration reading — directory descriptor plus `O_NOFOLLOW`
  at every path component, `fstat` checks (regular file, single hard link), bounded
  read even if the file grows; fail closed where unsupported; threat model documented.
- AUD-006-R1: ADR-0006 data ingestion trust gate (G1–G7) binding for Stage 01; OI-021 extended.
- OI-022: Dependabot for GitHub Actions, Docker, uv and the Docker uv bootstrap (PRs only,
  no auto-merge). Dockerfile `FROM` lines now carry the literal digest-pinned reference.
- Tests: 469 → 515 (CI). Report: `docs/STAGE_00_2_FINAL_AUDIT.md`.

### Security — Stage 00.1 independent audit remediation (AUD-001…AUD-014)
- Deeply immutable validated configuration (`FrozenList`, `FrozenMap`/`FrozenDict`).
- Single-read byte snapshot: the same bytes are validated and fingerprinted; symlinks,
  path traversal and unreadable files fail closed.
- YAML: explicit tags, anchors, aliases, merge keys, non-plain keys rejected; nesting
  depth and actual byte size bounded.
- Runtime settings constructed from one environment snapshot; case-only duplicates rejected.
- Ranking profiles validated by exact identifier against approved/pending sets and the registry.
- Dataset hashes verified against actual bytes; run context derived from runtime settings.
- GitHub Actions pinned to full commit SHAs; Docker base image pinned by verified digest
  `sha256:44cf1793…8c64`; exact build-backend and build-constraint pins; hash-pinned uv bootstrap.
- CI: pip-audit 2.10.1 (prod + dev) and checksum-verified Gitleaks 8.30.1 (full history + files).
- Security tests: dynamic import / process-execution detection and a runtime audit-hook probe.
- Precise negative Docker smoke test (exit code, structured error, no stdout).
- Embargo cross-check generic over declared holding horizons.
- Tests: 327 → 469. Report: `docs/STAGE_00_1_AUDIT_REMEDIATION.md`.

### Changed
- Container fields of validated config models are now tuples / read-only mappings
  (values unchanged).
- `authorize_dataset_use(provenance, payload, *, runtime, policy)` replaces the
  caller-supplied `context` parameter.

### Changed
- Stage 00 acceptance report and OPEN_ISSUES updated with actual GitHub Actions results (CI, Docker build, smoke tests passed); OI-012 and OI-013 resolved.

### Stage 00 — Project Initialization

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
