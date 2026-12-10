# Stage 00.2 — Final Audit Corrections

| Item | Value |
|---|---|
| Re-audit | Independent re-audit of `5d998ccdaf15c85f428ebfb665be20f912526924` (CI run 48429814001 independently confirmed) |
| Re-audit findings | AUD-001-R1 (HIGH), AUD-002-R1 (MEDIUM), AUD-006-R1 (HIGH before Stage 01), OI-022 approved |
| Owner decisions | OI-023 accepted · OI-024 deferred · OI-025 accepted · OI-026 accepted |
| Branch / PR | `stage/00-initialization` → PR #1 (open, **not merged**) |
| Implementation commit | `ee0ea48c092b7fa821371512f857044d621bdecf` — fix(stage-00): apply final audit corrections (Stage 00.2) |
| CI on implementation commit | **success** — [pull_request 48438848288](https://github.com/veryhappyman84/quantum-hedge-aibot/actions/runs/48438848288), [push 48438840083](https://github.com/veryhappyman84/quantum-hedge-aibot/actions/runs/48438840083) |
| Final status | **COMPLETE** — AUD-001-R1 and AUD-002-R1 fixed; AUD-006-R1 documented as binding Stage 01 gate (ADR-0006, OI-021); OI-022 implemented. Awaiting independent verification. |

This document is added in a follow-up `docs(stage-00)` commit; the final commit SHA and
its CI run are reported to the owner (a commit cannot contain its own SHA).

## 1. CI results on `ee0ea48` (actual values from job logs)

| Check | Result |
|---|---|
| `uv lock --check`, `uv sync --locked` | PASSED |
| Ruff lint / format (88 files) | PASSED |
| Mypy strict (67 source files) | PASSED |
| Pytest | **515 passed, 0 failed, 0 skipped** (Stage 00.1: 469) |
| Coverage (branch) | **99.92 %** — 1089 statements, 0 missed, 220 branches, 1 partial |
| Security tests (dedicated run) | 63 passed |
| Gitleaks 8.30.1 (checksum verified) | 7 commits scanned (full history) + working tree: **no leaks found** |
| pip-audit 2.10.1 (prod + dev) | **No known vulnerabilities found** |
| Docker build | PASSED from `python:3.12-slim-bookworm@sha256:44cf1793…8c64` |
| Smoke tests | RESEARCH_ONLY config OK · Python 3.12.16 / UID 10001 / x86_64 · forbidden env override → exit code 2 with structured error |

Local (development session, root): 514 passed, 1 skipped (OI-026, accepted).

## 2. AUD-001-R1 — FrozenDict internal mutability — FIXED

* **Root cause:** `FrozenDict._data` was an ordinary `dict`, so `frozen._data[k] = v`
  or `del frozen._data[k]` mutated the "immutable" mapping.
* **Correction (`core/immutable.py`):** the backing store is now a
  `types.MappingProxyType` over a private copy that no other code references. Values are
  deep-frozen on construction (`deep_freeze`: dict → `FrozenDict`, list/tuple → tuple,
  set → frozenset). `__copy__`/`__deepcopy__` return the same immutable instance;
  `__reduce__` pickles a plain copy and rebuilds a proxy-backed instance. The strategy
  registry is now a `FrozenDict` (`strategies/registry.py`). Strict validation unchanged.
* **Tests added (`tests/unit/test_immutability.py::TestFrozenDictBackingStore`):** direct
  `_data` item assignment, `_data` item deletion, absence of mutating methods, proxy type,
  nested mapping/list mutation, strategy registry, ranking profiles, bundle strategies /
  sectors / futures roots, hash consistency, configuration fingerprint consistency,
  JSON serialization round trip, pickle and deepcopy.
* **Residual:** Python cannot make objects absolutely tamper-proof against deliberate
  low-level access (e.g. `object.__setattr__` on slots or `gc` introspection); all public
  and conventional paths are closed.

## 3. AUD-002-R1 — Filesystem TOCTOU — FIXED (secure open + documented threat model)

* **Root cause:** the symlink check (`is_symlink`) and the subsequent `open()` were
  separate path lookups; a component could be swapped for a link in between.
* **Correction (`configuration/yaml_loader.py`, `loader.py`):**
  * The configuration directory is opened once (`O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC`).
  * Each file is reached component by component with `os.open(..., dir_fd=…)` and
    `O_NOFOLLOW`; a swapped-in link fails with `ELOOP`/`ENOTDIR` and is reported as
    "symbolic links are not permitted".
  * The opened descriptor is checked with `fstat`: regular file only (`O_NONBLOCK`
    prevents FIFOs from blocking), exactly one hard link, size limit; the read is
    bounded even if the file grows after `fstat`.
  * Platforms without `O_NOFOLLOW`/`dir_fd` support fail closed.
  * The single-read immutable byte snapshot is preserved: the same bytes are parsed,
    validated and fingerprinted (fingerprint value unchanged: `60ae5c40…f5aa`).
* **Threat model (documented in `docs/architecture/overview.md`, OI-027):** the
  configuration directory and its parents are trusted and application-owned (read-only
  in the container). The design protects against link swaps and hard links inside it,
  not against an attacker who already controls those parents or the application user.
* **Tests added (`tests/integration/test_config_integrity.py`):** file swapped for a
  link after discovery and path checks; directory swapped for a link; link pointing
  inside the directory; hard-linked file; FIFO; non-directory component; escaping
  relative paths; missing file/parent; unsupported platform fails closed; growth after
  `fstat`; symlinked directory at `open_directory`; errno mapping; no descriptor leaks.
* **Existing tests adapted (intent unchanged):** `test_each_file_read_exactly_once` now
  counts `read_relative` calls; `test_read_errors_are_wrapped` injects the I/O failure
  at `os.read` instead of `Path.open` (the code no longer uses `Path.open`).

## 4. AUD-006-R1 — Trusted runtime and provenance — DOCUMENTED BINDING GATE

Per instruction, the storage engine is not implemented in Stage 00.2. OI-021 is extended
and `docs/decisions/ADR-0006-data-ingestion-trust-gate.md` defines acceptance criteria
that must all be met, with tests, before any data ingestion:

| Gate | Requirement |
|---|---|
| G1 | Trusted, application-owned, immutable runtime context established at process start |
| G2 | No caller-controlled TEST authorisation at production ingestion boundaries |
| G3 | Immutable, content-addressed dataset snapshots, re-verified on every read |
| G4 | Source identity validation against enabled, owner-approved providers |
| G5 | Dataset manifest verification (files, hashes, timestamps, schema version) |
| G6 | Separation of synthetic and provider data (separate namespaces; storage rejects synthetic) |
| G7 | No silent substitution of synthetic, cached-unverified or interpolated data |

The `core/provenance.py` module docstring now states that its functions are validation
primitives, not a production trust boundary, and references ADR-0006.

## 5. OI-022 — Dependabot — IMPLEMENTED

* `.github/dependabot.yml`: `github-actions` (/), `docker` (/), `uv` (/), `pip`
  (`/docker`, the hash-pinned uv bootstrap); weekly; PR limits; `dependencies` labels;
  target `main`; commit prefix `chore(deps)`.
* Dependabot only opens PRs. Every PR triggers the full CI workflow (quality,
  security-scan, docker). No auto-merge configuration or workflow exists; tests forbid it.
* The Dockerfile now writes the digest-pinned base image literally on both `FROM` lines,
  because Dependabot cannot update `ARG` defaults. `test_docker_base_image_pinned_by_digest`
  was adapted accordingly and is stricter (all stages identical, digest required, no
  variable references).
* A uv bump proposed only for `docker/uv-requirements.txt` would fail
  `test_uv_version_consistent` until `[tool.uv] required-version` and CI `UV_VERSION`
  are updated together — intended.
* **Owner action recommended:** enable branch protection on `main` (required review and
  required status checks). This is a repository setting and was not changed.

## 6. Owner decisions recorded

OI-023 (static scanning limits) accepted · OI-024 (S02/S04/S05 holding horizons)
deferred · OI-025 (amd64-only verification) accepted · OI-026 (root-only local skip)
accepted. All recorded in `OPEN_ISSUES.md`.

## 7. Constraints honoured

No change to approved numerical research parameters; RESEARCH_ONLY preserved; no real
trading, broker interfaces or paid providers; no existing test removed (two adapted to
the new read path, one adapted to literal `FROM` lines, all with unchanged or stricter
intent); coverage ≥ 90 %; no merge; no force push; Stage 01 not started.
