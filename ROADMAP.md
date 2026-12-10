# ROADMAP

Every stage ends with an acceptance report and **stops for owner approval**.
No stage starts without explicit approval of the previous one.

| Stage | Name | Main deliverables | Status |
|---|---|---|---|
| 00 | Project Initialization | Structure, strict config schemas, strategy registry (metadata), safety guards, docs, uv.lock, Docker, CI; audit remediation 00.1/00.2 | **Closed** — audit PASS, merged, v0.1.0 |
| 01 | Market Data Foundation | Ingestion trust gate G1–G7 (ADR-0006) first; provider adapter contract, instrument registry, immutable normalized storage, provenance, data-quality checks | Not started — blocked on OI-001, OI-002, OI-020 |
| 02 | Core Statistical Engine | Returns, correlation, Engle–Granger cointegration with BH correction, OLS hedge, z-score, half-life, stability monitors | Not started |
| 03 | S01 Equity Pairs Trading | Same-sector pair discovery, filters, signals, exports | Not started |
| 04 | S02 SPY Versus | Beta/alpha/residual models, S02-A mean reversion, S02-B relative momentum, conflict handling | Not started |
| 05 | S03 Sector Neutral | Market/sector factor removal, leave-one-out baskets, neutrality constraints | Not started |
| 06 | S04 Futures Spreads | Intermarket, calendar and Treasury curve scanners on actual contracts | Not started |
| 07 | S05 Spot-Futures Basis | Fair value models, gross/net basis, cost decomposition, indicative vs executable-edge labels | Not started |
| 08 | Backtesting Laboratory | Walk-forward with purge/embargo, costs, ledger reconciliation, bootstrap | Not started |
| 09 | Virtual Portfolio and Risk Management | Risk budgets, exposure aggregation, VaR/ES, drawdown controls, stress tests | Not started |
| 10 | Opportunity Ranking and Research API | Scores with hard filters, signal contract, read-only API (no order API) | Not started |
| 11 | Dashboard, AI Agent and Notifications | Research dashboard, AI research reports (read-only), research alerts | Not started |
| 12 | Independent System Audit | SYS-001..020 verification, leakage and security audit | Not started |

## Dependencies introduced per stage (planned)

| Stage | Libraries (added only when needed) |
|---|---|
| 00 | pydantic, pydantic-settings, PyYAML; dev: pytest, pytest-cov, hypothesis, ruff, mypy, types-PyYAML |
| 01 | pyarrow / Parquet, duckdb, polars or pandas (to be confirmed) |
| 02 | numpy, scipy, statsmodels |
| 05 | cvxpy (basket optimisation, if needed) |
| 08 | scikit-learn (if needed) |
| 10 | fastapi, uvicorn |
| 11 | plotly |

Open decisions blocking later stages are tracked in [OPEN_ISSUES.md](OPEN_ISSUES.md).
