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
        │  StrictSafeLoader (no duplicate keys, true/false only, mapping root)
        ▼
  per-file Pydantic schema (extra=forbid, strict, frozen)
        ▼
  cross-file validation (single config_version, NAV consistency,
  embargo ≥ holding horizon, S04 roots ⊆ universe, ranking ⊆ registry)
        ▼
  assert_research_only()  →  ConfigBundle (+ SHA-256 fingerprint)
```

The loader also rejects missing files and **unexpected** YAML files in `config/`, so a
stray override file cannot be silently ignored or picked up.

## RESEARCH_ONLY enforcement — layers

1. **Schema**: `mode` is `Literal["RESEARCH_ONLY"]`; execution/real-money flags are
   `DisabledFlag` (only `false` validates); safeguards are `RequiredFlag`.
2. **YAML**: `yes`/`on`/`True` are not booleans, so they cannot flip a flag;
   duplicate keys cannot override a flag.
3. **Environment**: only `QH_CONFIG_DIR`, `QH_ENVIRONMENT`, `QH_LOG_LEVEL` are
   accepted; any other `QH_*` variable aborts startup.
4. **Runtime guard**: `assert_research_only()` re-checks the invariants and catches
   objects built with `model_construct`/`model_copy` that bypass validation.
5. **Code absence**: there is no execution code; `EXECUTION_CAPABILITIES` is empty.
   Security tests scan the AST of `src/` for order/broker identifiers and broker or
   network imports, and the lockfile for broker SDKs.
6. **Container**: no network, read-only root filesystem, non-root user, no ports.

## Data provenance

`DatasetProvenance` (data type, source, dataset id, SHA-256 hash, UTC creation time,
label) is mandatory. `authorize_dataset_use()` allows `SYNTHETIC_FIXTURE` data only in
the `TEST` run context and refuses it everywhere else.

## Time

Storage and internal timestamps are UTC (`storage_timezone: UTC`, enforced). Session
logic uses `America/New_York` (validated IANA zone).
