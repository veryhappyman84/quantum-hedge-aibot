# QUANTUM HEDGE AI — Arbitrage Intelligence Engine

Independent multi-asset **quantitative research engine** for US equities, ETFs,
listed futures and spot benchmarks.

> **Mode: `RESEARCH_ONLY`.** The system cannot place orders, connect to broker
> trading APIs or manage real money. All portfolios are virtual
> (initial virtual NAV: **USD 500,000**). Statistical arbitrage is not risk-free
> arbitrage, and every threshold in `config/` is a provisional research hypothesis
> that has not been validated by backtesting.

## Status

| Stage | Scope | Status |
|---|---|---|
| 00 / 00.1 / 00.2 | Project initialization + audit remediation + final corrections | **Closed** — independent audit PASS, merged (PR #1), v0.1.0 |
| 01–12 | See [ROADMAP.md](ROADMAP.md) | Not started — Stage 01 awaits owner decisions (OI-001, OI-002, OI-020) and gates G1–G7 |

No strategy logic, market data adapters or calculations exist yet.

## Research strategies (registered, not implemented)

| ID | Strategy | Variants |
|---|---|---|
| S01 | Equity Pairs Trading | — |
| S02 | SPY Versus Relative Value | S02-A Mean Reversion, S02-B Relative Momentum |
| S03 | Sector Neutral Statistical Arbitrage | — |
| S04 | Futures Spread Research | S04-A Intermarket, S04-B Calendar, S04-C Treasury Yield Curve |
| S05 | Spot-Futures Basis Arbitrage | — |

## Quick start

Requirements: [uv](https://docs.astral.sh/uv/) and Python 3.12 (uv can install it).

```bash
uv sync --locked                     # reproducible install from uv.lock
uv run quantum-hedge validate-config # validate every configuration file
uv run pytest --cov                  # full test suite with coverage
uv run ruff check . && uv run ruff format --check . && uv run mypy
```

Docker (no network, read-only filesystem, non-root):

```bash
docker compose build
docker compose run --rm research
```

## Repository layout

```text
config/            versioned YAML configuration (strict schemas, unknown keys rejected)
src/quantum_hedge/ core, configuration, market_data, instruments, statistics,
                   strategies/s01..s05, ranking, backtesting, risk, portfolio,
                   ai_research, api, notifications, storage, monitoring
tests/             unit, integration, regression, property, security, fixtures (synthetic only)
docs/              architecture, specifications, decisions (ADRs), stage acceptance reports
dashboard/ scripts/ data/   placeholders for later stages (data/ is git-ignored)
```

## Safety model (summary)

* Execution flags in `config/system.yaml` can only be `false`; any other value fails
  validation. A runtime guard re-checks the invariants even if validation is bypassed.
* No order-execution identifiers, broker SDKs or network clients exist in `src/`
  (AST-based security tests).
* Unknown configuration keys, unknown configuration files and unknown `QH_*`
  environment variables are rejected.
* YAML booleans are restricted to `true`/`false`; duplicate keys, explicit tags, anchors,
  aliases and merge keys are rejected.
* Validated configuration is deeply immutable and fingerprinted from the exact bytes validated.
* Synthetic data is accepted only as labelled test fixtures in the `TEST` context.

Details: [docs/architecture/overview.md](docs/architecture/overview.md) and
[docs/decisions/](docs/decisions/).

## Contributing

Read [AGENTS.md](AGENTS.md) first. Unresolved questions live in
[OPEN_ISSUES.md](OPEN_ISSUES.md); changes are recorded in [CHANGELOG.md](CHANGELOG.md).
