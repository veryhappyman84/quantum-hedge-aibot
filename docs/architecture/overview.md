# Architecture overview (Stage 00)

## Purpose

QUANTUM HEDGE AI is an independent research engine. It produces research candidates,
statistics and virtual simulations. It never executes trades.

## Target pipeline (spec section 2)

```text
provider adapters (read-only)
   → immutable normalized data (+ provenance, dataset hash)
   → instrument registry (point-in-time)
   → statistical engine
   → independent strategy scanners S01..S05
   → hard filters
   → ranking
   → virtual risk / virtual portfolio
   → research API / dashboard / AI reports / notifications
```

The AI research agent reads validated metrics only. It cannot modify numerical
results, parameters or risk settings, and there is no order path to reach.

## Package map

| Package | Module (spec) | Stage | Stage 00 content |
|---|---|---|---|
| `core` | shared primitives | 00 | errors, `StrictModel`, safety guard, provenance |
| `configuration` | configuration | 00 | YAML loader, schemas, cross-file validation, runtime settings |
| `market_data` | Market Data Engine | 01 | read-only provider capability contract |
| `instruments` | Instrument Registry | 01 | package boundary |
| `storage` | storage | 01 | package boundary |
| `monitoring` | Audit and Monitoring Engine | 01+ | package boundary |
| `statistics` | Statistical, Correlation, Cointegration Engines | 02 | package boundary |
| `strategies/s01..s05` | five strategies | 03–07 | registry metadata, `STRATEGY_ID` constants |
| `backtesting` | Backtesting Engine | 08 | package boundary |
| `risk`, `portfolio` | Independent Risk / Virtual Portfolio | 09 | package boundary |
| `ranking`, `api` | Opportunity Ranking / Research API | 10 | package boundary |
| `ai_research`, `notifications` | AI Agent / Notifications | 11 | package boundary |
| `dashboard/` (top level) | Research Dashboard | 11 | placeholder README |

Dependency direction: `core` depends on nothing internal; `configuration` depends on
`core` and the strategy registry; later engines depend on `core` + `configuration`.
Strategies are independent and never import each other.

## Configuration architecture

```text
config/
  system.yaml  universe.yaml  risk.yaml  providers.yaml  backtesting.yaml  ranking.yaml
  strategies/s01..s05_*.yaml
        │  race-free read: dir fd + O_NOFOLLOW per component, fstat (regular, nlink=1),
        │  single bounded read per file → immutable byte snapshot
        │  StrictSafeLoader (no duplicate keys, true/false only, no tags/anchors/aliases/
        │  merge keys, plain string keys, depth ≤ 16, mapping root)
        ▼
  per-file Pydantic schema (extra=forbid, strict, frozen; tuples / FrozenDict = deep immutability)
        ▼
  cross-file validation (single config_version, NAV consistency,
  embargo ≥ holding horizon, S04 roots ⊆ universe, ranking ⊆ registry)
        ▼
  assert_research_only()  →  ConfigBundle (+ SHA-256 fingerprint of the same snapshot bytes)
```

The loader also rejects missing files and **unexpected** YAML files in `config/`, so a
stray override file cannot be silently ignored or picked up.

## Configuration file threat model (AUD-002-R1)

The configuration directory and its parents are trusted and application-owned (read-only
in the container). Inside it no path component may be a symbolic link, and a component
replaced by a link after discovery is refused because every component is opened with
`O_NOFOLLOW` relative to an already-open directory descriptor. Files must be regular and
singly linked; reads are bounded. Platforms without `O_NOFOLLOW`/`dir_fd` fail closed.

## RESEARCH_ONLY enforcement — layers

1. **Schema**: `mode` is `Literal["RESEARCH_ONLY"]`; execution/real-money flags are
   `DisabledFlag` (only `false` validates); safeguards are `RequiredFlag`.
2. **YAML**: `yes`/`on`/`True` are not booleans, so they cannot flip a flag;
   duplicate keys, explicit tags (`!!bool yes`), anchors/aliases and merge keys cannot
   override or smuggle a value.
3. **Environment**: only `QH_CONFIG_DIR`, `QH_ENVIRONMENT`, `QH_LOG_LEVEL` are
   accepted (one snapshot, case-insensitive, case duplicates rejected); any other
   `QH_*` variable aborts startup.
4. **Runtime guard**: `assert_research_only()` re-checks the invariants and catches
   objects built with `model_construct`/`model_copy` that bypass validation.
5. **Code absence**: there is no execution code; `EXECUTION_CAPABILITIES` is empty.
   Security tests scan the AST of `src/` for order/broker identifiers, broker, network,
   process-execution and dynamic-loading imports/calls, and the lockfile for broker SDKs.
   A runtime CPython audit-hook probe fails on any network or process activity during
   import and configuration validation.
6. **Container**: no network, read-only root filesystem, non-root user, no ports.

## Data provenance

`DatasetProvenance` (data type, source, dataset id, SHA-256 hash, UTC creation time,
label) is mandatory. `authorize_dataset_use()` first verifies the SHA-256 of the actual
bytes, then derives the run context from validated runtime settings (only
`QH_ENVIRONMENT=test` is `TEST`) and allows `SYNTHETIC_FIXTURE` data only there.
Enforcement at ingestion/storage boundaries is the binding Stage 01 gate G1–G7 in
`docs/decisions/ADR-0006-data-ingestion-trust-gate.md` (OI-021).

## Supply chain

Actions pinned to full commit SHAs; base image pinned by registry-verified digest;
exact build-backend and build-constraint pins; hash-pinned uv bootstrap; `uv.lock`
with hashes; CI runs pip-audit (prod + dev) and checksum-verified Gitleaks over the
full Git history. Dependabot proposes updates as PRs (no auto-merge); every update must
pass full CI and owner review.

## Time

Storage and internal timestamps are UTC (`storage_timezone: UTC`, enforced). Session
logic uses `America/New_York` (validated IANA zone).
