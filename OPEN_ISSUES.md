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
| OI-014 | Supply-chain pinning of actions and base image. | Stage 00.1 | — | **RESOLVED** (AUD-007/008) — actions pinned to full SHAs, base image pinned by verified digest. |
| OI-015 | Dedicated secret scanning. | Stage 00.1 | — | **RESOLVED** (AUD-011) — checksum-verified Gitleaks over full history and files. Enabling GitHub secret scanning / push protection remains an owner setting. |
| OI-016 | `security.audit_logging: true` is enforced in config, but the audit trail itself (SYS-017) is not implemented yet. | Stage 01 | MEDIUM | Implement in `monitoring/` with storage. |
| OI-017 | S01 universe filters from spec section 5 (min price $10, market cap $2bn, ADV $20m, history 756 sessions) are not in the spec's S01 YAML block and therefore not in `s01_equity_pairs.yaml`. | Stage 03 | MEDIUM | Add as schema fields with owner approval (no silent parameter addition in Stage 00). |
| OI-018 | Repository visibility is **public** while `pyproject.toml` declares a proprietary licence and no LICENSE file exists. | Stage 01 | MEDIUM | Owner to choose: make repository private, or choose a licence. |
| OI-019 | Treasury futures contract metadata (CTD, DV01, conversion factors) source not identified. | Stage 06 | HIGH | Part of OI-001 provider selection. |
| OI-020 | Provider schema locks `enabled: false` for every provider in Stage 00; enabling a read-only provider in Stage 01 requires an approved schema change. | Stage 01 | LOW | Intentional fail-closed design; revisit with OI-001. |

## Raised during Stage 00.1 (audit remediation)

| ID | Issue | Needed by | Severity | Status / proposal |
|---|---|---|---|---|
| OI-021 | AUD-006 / AUD-006-R1: data ingestion trust gate. Required before any ingestion: (G1) trusted application-owned immutable runtime context; (G2) no caller-controlled TEST authorisation at production ingestion boundaries; (G3) immutable, content-addressed, re-verified dataset snapshots; (G4) source identity validation against approved providers; (G5) dataset manifest verification; (G6) separation of synthetic and provider data; (G7) no silent substitution of synthetic or unverified data. | **Before any Stage 01 ingestion** | HIGH | **OPEN — binding gate**, acceptance criteria in `docs/decisions/ADR-0006-data-ingestion-trust-gate.md`. Storage engine intentionally not implemented in Stage 00.2. |
| OI-022 | Automated dependency update proposals. | Stage 00.2 | — | **RESOLVED** (owner-approved) — `.github/dependabot.yml` for GitHub Actions, Docker, uv and the Docker uv bootstrap. PRs only; full CI required; owner approval before merge; no auto-merge (enforced by tests). Branch protection (required reviews and status checks on `main`) is an owner repository setting — recommended. |
| OI-023 | AUD-012 residual: static scan is a finite list, not a sandbox; runtime audit-hook probe covers import and config-validation paths only. | Ongoing | MEDIUM | **ACCEPTED by owner (Stage 00.2)** as a documented limitation. Extend the runtime probe to each new entry point as stages add them. |
| OI-024 | AUD-014 residual: holding horizons for S02, S04, S05 are not defined in the approved spec; the embargo check covers them automatically once declared. | Stages 04, 06, 07 | MEDIUM | **DEFERRED by owner (Stage 00.2)** until strategy-specific horizons are approved. |
| OI-025 | Docker smoke tests run on linux/amd64 only. | — | LOW | **ACCEPTED by owner (Stage 00.2)** for the current stage. |
| OI-026 | `test_unreadable_file_fails_closed` is skipped when tests run as root (development container); it runs in CI as a non-root user. | — | LOW | **ACCEPTED by owner (Stage 00.2)**. |

## Raised during Stage 00.2 (final audit corrections)

| ID | Issue | Needed by | Severity | Status / proposal |
|---|---|---|---|---|
| OI-027 | AUD-002-R1 threat model: the configuration directory and its parent directories are trusted and application-owned. Race-free opening (dir fd + `O_NOFOLLOW` per component, `fstat` regular-file and single-link checks) protects against link swaps inside it; it does not defend against an attacker who can already write to the trusted directory's parents or run as the application user. | — | LOW | Documented and enforced (fail closed on platforms without `O_NOFOLLOW`/`dir_fd`). Keep `config/` read-only in deployment. |

## Raised at Stage 00 closure

| ID | Issue | Needed by | Severity | Status / proposal |
|---|---|---|---|---|
| OI-028 | Annotated tag `v0.1.0` on `e29dc86` could not be pushed from the development session: its git proxy refuses tag pushes (HTTP 403). | Now | LOW | **Owner action:** create the tag in GitHub (Releases → new release, tag `v0.1.0`, target `e29dc86`) or run `git tag -a v0.1.0 e29dc8654ed9bd2bdedf8e8855d3090c4dc612fb -m "QUANTUM HEDGE AI v0.1.0 - Stage 00"` and `git push origin v0.1.0`. |
| OI-029 | First Dependabot PRs: #2 checkout 4.4.0→7.0.1, #3 setup-uv 6.8.0→10.4.2, #4 upload-artifact 4.6.2→7.0.2 (CI green, major versions); #5 python 3.12→3.13 (CI fails — conflicts with the approved Python 3.12 requirement); #6/#7 uv 0.11.32→0.13.13 (CI fails — each bumps only one of the three places the uv version is pinned). | Owner review | MEDIUM | Nothing merged. Proposals: review #2–#4 individually; close #5 and add a Dependabot `ignore` rule for Python minor/major updates of the base image; replace #6/#7 with one coordinated uv update (pyproject `required-version`, CI `UV_VERSION`, `docker/uv-requirements.txt`). Config changes require owner approval. |
| OI-030 | `main` has no branch protection. | Before Stage 01 | MEDIUM | **Recommended owner setting:** protect `main`; require PRs with owner approval; require status checks *Lint, types, tests, config & security checks*, *Secret and dependency vulnerability scanning*, *Docker build and smoke test*; disallow force pushes and deletions. Not changed by the developer. |
