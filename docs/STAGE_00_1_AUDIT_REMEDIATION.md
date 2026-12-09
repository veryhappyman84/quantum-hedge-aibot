# Stage 00.1 — Independent Audit Remediation

| Item | Value |
|---|---|
| Audit | QUANTUM HEDGE AI — Independent Source Code & CI Audit (2026-12-09), audited head `eb052a2` |
| Audit decision | CONDITIONAL PASS — 3 High, 11 Medium (AUD-001…AUD-014) |
| Branch / PR | `stage/00-initialization` → PR #1 (open, **not merged**) |
| Remediation commits | `69f213f` fix(stage-00): remediate independent audit findings · `d197457` fix(ci): capture expected failure in negative Docker smoke test · `2b1b75a` fix(security): pin verified Docker image digest |
| Verified code head | `2b1b75a2` — CI success: [push 48429270639](https://github.com/veryhappyman84/quantum-hedge-aibot/actions/runs/48429270639), [pull_request 48429280283](https://github.com/veryhappyman84/quantum-hedge-aibot/actions/runs/48429280283) |
| Final status | **REMEDIATED — 14/14 findings addressed** (12 fully fixed, 2 fixed with explicitly gated Stage 01+ residuals: AUD-006, AUD-014). Awaiting independent re-audit. |

This document is added in a follow-up `docs(stage-00)` commit; its own CI result is
reported in the owner's Stage 00.1 report (a commit cannot record its own SHA).

## 1. Results summary (CI on `2b1b75a`, actual values)

| Check | Result |
|---|---|
| `uv lock --check`, `uv sync --locked` | PASSED |
| Ruff lint / format (85 files) | PASSED |
| Mypy strict (66 source files) | PASSED |
| Pytest | **469 passed, 0 failed** (Stage 00: 327) |
| Coverage (branch) | **99.92 %** — 1005 statements, 0 missed, 188 branches, 1 partial (gate 90 %) |
| Security tests (dedicated run) | 51 passed |
| Gitleaks 8.30.1 (checksum `551f6fc8…70eb` verified) | Full history (`fetch-depth: 0`, 5 commits scanned) and working tree: **no leaks found**, findings redacted |
| pip-audit 2.10.1 (prod + dev, hash-pinned) | **No known vulnerabilities found** |
| Docker build | PASSED, base `python:3.12-slim-bookworm@sha256:44cf1793…8c64` |
| Smoke: RESEARCH_ONLY config | PASSED |
| Smoke: Python 3.12.16 / UID 10001 / x86_64 | PASSED |
| Smoke: forbidden env override (precise) | PASSED — exit code 2, empty stdout, structured `ERROR` naming `QH_LIVE_TRADING_ENABLED` |

Local (development session, root user): 468 passed, 1 skipped
(`test_unreadable_file_fails_closed` — root ignores file permissions; it runs and
passes in CI as a non-root user). Local Docker remains unavailable (Docker Hub blocked);
all Docker results above are from CI.

Intermediate run [48428925250](https://github.com/veryhappyman84/quantum-hedge-aibot/actions/runs/48428925250)
on `69f213f` **failed** in the new negative smoke test: GitHub Actions runs bash with
`-e`, so the intentionally failing container aborted the step before the assertions.
Fixed in `d197457` (errexit disabled only around that command; verified locally under
`bash -e` including a negative control). The same run produced the base-image digest.

## 2. Findings

### AUD-001 — HIGH — Deep configuration immutability — FIXED
* **Root cause:** `frozen=True` blocks attribute assignment only; nested `list`/`dict`
  values, `ConfigBundle.strategies` (`dict`) and module-level mappings stayed mutable.
* **Correction:** new `core/immutable.py`: `FrozenList[T]` (list input → `tuple`) and
  `FrozenMap[K, V]` (→ hashable, picklable read-only `FrozenDict` built from a private
  copy). Every container field in every config schema converted; fixed-size pairs are
  `tuple[X, X]`. `ConfigBundle.strategies` is a `FrozenDict`; `CORE_FILES` and
  `STRATEGY_CONFIG_MODELS` are read-only. Element validation stays strict.
* **Files:** `core/immutable.py`; `configuration/{common,universe,providers,backtesting,ranking,strategies,loader}.py`; `market_data/interfaces.py`.
* **Tests:** `tests/unit/test_immutability.py` — 17 mutation attempts (nested lists,
  sector/profile/strategy mappings, registry, module mappings), bundle/fingerprint
  unchanged after attempts, no reference to caller input, strict elements preserved,
  hashing, `model_dump` round trip, `FrozenDict` protocol/pickle/deepcopy.
* **Result:** PASSED.

### AUD-002 — HIGH — Fingerprint integrity / TOCTOU — FIXED
* **Root cause:** files were read for validation and read again for hashing.
* **Correction:** `read_snapshot()` reads each file once (bounded read) into an
  immutable `FrozenDict[path, bytes]`; parsing, validation and `fingerprint_snapshot()`
  all use those bytes. Symbolic links (files, subdirectories, the config directory) are
  rejected; `_safe_path()` rejects traversal outside `config/`; OS read errors become
  `ConfigurationError`. The fingerprint algorithm is unchanged, so the value for the
  shipped config is identical (`60ae5c40…f5aa`).
* **Files:** `configuration/loader.py`, `configuration/yaml_loader.py`.
* **Tests:** `tests/integration/test_config_integrity.py` — independent hash
  recomputation, determinism, exactly one read per file, concurrent on-disk
  modification during load (validated values and fingerprint still match the snapshot),
  symlink cases, traversal, oversized file, unreadable file, wrapped I/O errors.
* **Result:** PASSED.

### AUD-003 — MEDIUM — YAML parser hardening — FIXED
* **Root cause:** merge keys skipped in duplicate checks; explicit tags (e.g.
  `!!bool yes`) bypassed implicit scalar rules; no alias/nesting bounds; size checked
  via `stat` before reading.
* **Correction:** `StrictSafeLoader` rejects explicit tags, anchors, aliases, merge keys,
  non-plain or non-string keys and duplicate keys; nesting limited to 16 levels; size
  enforced on the actual bytes read.
* **Tests:** `tests/unit/test_yaml_loader.py` (47 tests) — tag variants, anchors/aliases,
  "billion laughs", depth limit and boundary, multibyte size limit, exact-limit
  acceptance, malformed keys, controlled errors, shipped configs still parse.
  Existing test `test_merge_keys_still_work` was **replaced** by `test_merge_keys_rejected`
  because the audit requires merge keys to be prohibited (a tightening, not a weakening).
* **Result:** PASSED.

### AUD-004 — MEDIUM — Runtime environment consistency — FIXED
* **Root cause:** a supplied mapping was validated but `RuntimeSettings()` re-read the
  process environment.
* **Correction:** one snapshot is validated and used for construction;
  `RuntimeSettings` reads no environment by itself (`settings_customise_sources` → init
  values only). Names are case-insensitive; names differing only in case are rejected.
* **Tests:** `tests/unit/test_settings.py` — mapping precedence, process env ignored,
  model never reads env, lowercase names, case duplicates, prohibited execution flags.
* **Result:** PASSED.

### AUD-005 — MEDIUM — Exact strategy profile validation — FIXED
* **Correction:** `ranking.py` defines the approved active profiles
  (`S01, S02-A, S03, S04-statistical, S05`) and pending profiles (`S02-B, S04-seasonal`).
  Unknown profiles, missing required profiles and promotion of a pending profile without
  approved weights are rejected. The loader re-checks complete identifiers against the
  registry (base strategy and, for `S0X-Y`, the registered variant).
* **Tests:** `test_config_schemas.py` (unknown variants `S01-Z`, `S03-B`, …; each missing
  active profile; missing pending; promotion) and a schema-bypass defense test in
  `test_config_bundle.py`.
* **Result:** PASSED. Approved weights unchanged.

### AUD-006 — HIGH before Stage 01 — Dataset provenance integrity — FIXED (primitives) / GATED (ingestion)
* **Correction:** `verify_dataset_bytes()` compares SHA-256 of the actual bytes
  (constant-time); `authorize_dataset_use(provenance, payload, runtime=…, policy=…)`
  verifies integrity first and derives the run context from validated runtime settings
  (`QH_ENVIRONMENT=test` → `TEST`, everything else → `RESEARCH`); callers can no longer
  choose the context. Non-`DatasetProvenance` input and non-bytes payloads are rejected.
* **Tests:** `tests/unit/test_provenance.py`, `tests/security/test_synthetic_fixtures.py`
  — tampered bytes, substituted payloads, context per environment, policy tampering,
  shipped fixture verified by hash.
* **Deferred (Stage 01 gate, OI-021):** enforcement at ingestion and storage boundaries
  (every stored dataset hashed at write, verified at read; source allow-list; no silent
  substitution path). Not implemented now by instruction; must be in place before any
  real data is ingested.

### AUD-007 — MEDIUM — GitHub Actions pinned by tag — FIXED
`actions/checkout@11d5960a…7262 # v4.4.0`, `astral-sh/setup-uv@d0cc045d…88e # v6.8.0`,
`actions/upload-artifact@ea165f8d…fa02 # v4.6.2` — SHAs resolved with `git ls-remote`
against the official repositories. Test: `test_every_action_pinned_to_full_commit_sha`.

### AUD-008 — MEDIUM — Docker base image digest — FIXED
Digest read from Docker Hub by a temporary CI step (run 48428925250):
`sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64`
(multi-arch index for `python:3.12-slim-bookworm`); verified for linux/amd64 as
Python 3.12.16, `x86_64`, Debian 12 bookworm. Pinned in the Dockerfile; temporary step
removed in `2b1b75a`. Tests: `test_docker_base_image_pinned_by_digest`,
`test_temporary_digest_step_removed`. Smoke test asserts Python 3.12 / x86_64 at runtime.

### AUD-009 — MEDIUM — Build dependency reproducibility — FIXED
`hatchling==1.33.0`; `[tool.uv] build-constraint-dependencies` pin hatchling,
packaging, pathspec, pluggy, tomlkit, trove-classifiers; `required-version = "==0.11.32"`;
Docker installs uv 0.11.32 with `pip --require-hashes` from `docker/uv-requirements.txt`
(SHA-256 of the manylinux x86_64/aarch64 wheels from PyPI). Tests in
`test_supply_chain.py`.

### AUD-010 — MEDIUM — Dependency vulnerability scanning — FIXED
New CI job runs `pip-audit==2.10.1` over `uv export --all-groups` (production and
development, `--require-hashes --strict`). Actual result: no known vulnerabilities.
No ignores configured; suppression patterns are forbidden by a test. If the scanner is
unavailable the step fails (never reported as passed).

### AUD-011 — MEDIUM — Secret scanning — FIXED
Gitleaks 8.30.1 downloaded from the official release and verified with
`sha256sum --check --strict` against the checksum published in the release's
`checksums.txt`; scans full Git history (`--log-opts=--all`, `fetch-depth: 0`) and the
working tree with `--redact`. Actual result: no leaks. The pytest pattern scan remains
as a fast local check.

### AUD-012 — MEDIUM — Security scanner limitations — FIXED (residual documented)
* Static scan extended: imports of `subprocess`, `ctypes`, `cffi`, `multiprocessing`,
  `pickle`, `marshal`, `shelve`, `importlib`, `runpy`, `http`, `urllib`, `ssl`, `ftplib`,
  `smtplib`, `xmlrpc`, `socketserver`, `grpc`, `paramiko`, …; calls to `eval`, `exec`,
  `compile`, `__import__`, `importlib.import_module`, `os.system/popen/exec*/spawn*/posix_spawn/fork`,
  aliased `from os import system`, and `getattr(os, …)`.
* Runtime check: a CPython audit-hook probe imports every module and runs
  `validate-config` in a separate interpreter; any socket, subprocess, exec/spawn,
  `ctypes.dlopen` or urllib event fails the test. Negative controls prove it detects
  violations.
* **Residual (OI-023):** static analysis is still a finite list and not a sandbox; the
  runtime probe covers import and config validation paths only. Container isolation
  (no network, read-only, dropped capabilities, non-root) remains the outer control.

### AUD-013 — MEDIUM — Negative smoke test specificity — FIXED
Asserts exit code exactly 2, empty stdout, JSON `status: ERROR`, the rejected variable
name `QH_LIVE_TRADING_ENABLED`, `not permitted`, and no success output. Actual CI:
`exit code: 2`, `negative smoke test passed`.

### AUD-014 — MEDIUM — Backtesting embargo coverage — FIXED (generic) / DEFERRED (horizons)
The embargo cross-check now covers **every** strategy config declaring
`max_holding_sessions` (no hard-coded S01/S03). The approved spec declares holding
horizons only for S01 and S03; none were invented for S02/S04/S05. A test proves a
future strategy with a horizon is enforced automatically; another documents which
strategies currently declare one. **Deferred (OI-024):** approved horizons for
S02/S04/S05 when those stages are implemented.

## 3. Constraints honoured

No strategy mathematics, no change to approved numerical parameters (regression tests
compare identical values, now as tuples), no paid providers, no broker/execution
interfaces, RESEARCH_ONLY preserved, no existing test removed or weakened (one test
replaced by a stricter one, see AUD-003), no merge, no force push, no visibility change.

## 4. Remaining limitations

* AUD-006 ingestion/storage enforcement and AUD-014 horizons are Stage 01+ gates.
* Docker verified for linux/amd64 only; the pinned index also covers other architectures
  but they are not smoke-tested.
* The pinned base image will not receive upstream security patches automatically; a
  documented re-pin process (and Dependabot) is proposed (OI-022).
* Passing CI and coverage do not prove absence of vulnerabilities.
