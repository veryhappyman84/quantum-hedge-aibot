# OPEN ISSUES

Register of unresolved decisions. Each must be resolved before the stage that depends
on it. Production inputs are never invented to close an issue.

Severity: **BLOCKER** (blocks the named stage), **HIGH**, **MEDIUM**, **LOW**.

## Carried over from Technical Specification v1.0 (section 16)

| ID | Issue | Needed by | Severity | Owner decision required |
|---|---|---|---|---|
| OI-001 | Exact market data provider subscriptions, entitlements and historical coverage (IBKR read-only, Databento, ThetaData, FRED, SEC EDGAR, exchange data, crypto spot feeds) | Stage 01 | BLOCKER | Yes |
| OI-002 | Source of point-in-time index constituents, delisted securities, corporate actions and historical borrow rates/availability | Stage 01 | BLOCKER | Yes |
| OI-003 | Precise structural-break and beta-instability estimators (definition of `max_relative_beta_instability`, `max_beta_instability`) | Stage 02 | HIGH | Yes |
| OI-004 | Score normalization method and missing-score policy details | Stage 10 | HIGH | Yes |
| OI-005 | S02-B relative momentum and S04-B seasonal ranking weight profiles (recorded as `PENDING_OWNER_APPROVAL` in `ranking.yaml`) | Stage 04 / 06 / 10 | HIGH | Yes |
| OI-006 | Cost schedules: commissions, slippage, borrow, financing, exchange fees | Stage 08 | HIGH | Yes |
| OI-007 | Stress scenario shock calibration (coherent multi-asset shocks) | Stage 09 | HIGH | Yes |
| OI-008 | Margin model for futures and short equity positions | Stage 09 | HIGH | Yes |
| OI-009 | Sector basket weight data for S03 leave-one-out (otherwise `ETF_PROXY_MODEL`) | Stage 05 | HIGH | Yes |
| OI-010 | Sample-size promotion thresholds for rare strategies (basis, calendar spreads) | Stage 08 | MEDIUM | Yes |
| OI-011 | Owner approval of consolidated parameter values (S01 min price $10, holding 20 sessions; S05 min edge 10 bps; margin cap 35 %; OOS Sharpe 1.0; PF 1.2) | Stage 03+ | HIGH | Yes |

## Raised during Stage 00

| ID | Issue | Needed by | Severity | Status / proposal |
|---|---|---|---|---|
| OI-012 | GitHub repository `veryhappyman84/quantum-hedge-aibot` was **empty** (no commits, no branches). A Pull Request needs an existing base branch `main`. | Stage 00 PR | — | **RESOLVED** — owner approved an empty root commit on `main`; PR #1 opened. |
| OI-013 | Docker image build and container smoke test could not run locally: this session's network policy blocks Docker Hub (`registry-1.docker.io`). | Stage 00 acceptance | — | **RESOLVED** — Docker build and smoke tests passed in GitHub Actions (runs 48419572565, 48419625819). Local builds remain unavailable in this dev environment. |
| OI-014 | Supply-chain pinning: GitHub Actions referenced by major tag (`@v4`, `@v6`), base image by tag (`python:3.12-slim-bookworm`), not by commit SHA / digest. | Stage 01 | MEDIUM | Propose pinning to SHAs/digests plus Dependabot. |
| OI-015 | Secret scanning relies on a pattern-based pytest check; no dedicated scanner (e.g. gitleaks) or GitHub secret scanning confirmation yet. | Stage 01 | MEDIUM | Propose adding gitleaks to CI and enabling GitHub secret scanning / push protection. |
| OI-016 | `security.audit_logging: true` is enforced in config, but the audit trail itself (SYS-017) is not implemented yet. | Stage 01 | MEDIUM | Implement in `monitoring/` with storage. |
| OI-017 | S01 universe filters from spec section 5 (min price $10, market cap $2bn, ADV $20m, history 756 sessions) are not in the spec's S01 YAML block and therefore not in `s01_equity_pairs.yaml`. | Stage 03 | MEDIUM | Add as schema fields with owner approval (no silent parameter addition in Stage 00). |
| OI-018 | Repository visibility is **public** while `pyproject.toml` declares a proprietary licence and no LICENSE file exists. | Stage 01 | MEDIUM | Owner to choose: make repository private, or choose a licence. |
| OI-019 | Treasury futures contract metadata (CTD, DV01, conversion factors) source not identified. | Stage 06 | HIGH | Part of OI-001 provider selection. |
| OI-020 | Provider schema locks `enabled: false` for every provider in Stage 00; enabling a read-only provider in Stage 01 requires an approved schema change. | Stage 01 | LOW | Intentional fail-closed design; revisit with OI-001. |
