# ADR-0006: Data ingestion trust gate (AUD-006-R1)

**Status:** Accepted (Stage 00.2) — binding acceptance criteria for Stage 01 · **Date:** 2026-12-09

## Context
Stage 00/00.1 provide provenance primitives: `DatasetProvenance`, byte-level SHA-256
verification (`verify_dataset_bytes`) and a run context derived from runtime settings
(`resolve_run_context`). The independent re-audit (AUD-006-R1) requires that these do
not become the only line of defence once real data is ingested: a caller could still
construct settings with `environment="test"`, and there is no storage boundary yet.

## Decision
No market data may be ingested (Stage 01 or later) until **all** of the following are
implemented, tested and independently verified. They are tracked as OI-021.

| ID | Requirement | Acceptance evidence required |
|---|---|---|
| G1 | **Trusted, application-owned runtime context.** The run context is established once at process start by the application entry point from the validated environment snapshot and is then immutable. Library code cannot construct or pass a context. | Test: ingestion API has no context parameter; attempts to alter the context after start fail. |
| G2 | **No caller-controlled TEST authorisation at production ingestion boundaries.** The ingestion and storage APIs reject `SYNTHETIC_FIXTURE` data unconditionally; the `TEST` path exists only in test-only fixtures/helpers not importable from production entry points. | Test: synthetic dataset refused by ingestion even with `QH_ENVIRONMENT=test`; static test that production modules do not import test helpers. |
| G3 | **Immutable verified dataset snapshots.** Datasets are written once to content-addressed storage (path derived from SHA-256), never modified in place; every read re-verifies the hash. | Tests: write-once enforcement, tamper-on-disk detection at read, deterministic hashes. |
| G4 | **Source identity validation.** Every dataset names a provider from an allow-list in `providers.yaml` that is enabled and owner-approved; unknown or disabled sources are rejected. | Tests: unknown provider, disabled provider, provider without approval all rejected. |
| G5 | **Dataset manifest verification.** Each dataset has a manifest (provider, dataset id/version, event/availability/ingestion timestamps, row count, schema version, file hashes). The manifest is hashed and verified before use; any mismatch fails closed. | Tests: altered manifest, missing file, extra file, hash mismatch, schema mismatch. |
| G6 | **Separation of synthetic and provider data.** Synthetic fixtures live only under `tests/fixtures/synthetic/`; the storage root rejects any dataset labelled synthetic; the two never share a namespace. | Tests: synthetic label or path refused by storage; fixture directory not reachable from storage root. |
| G7 | **No silent substitution.** Missing or failed provider data produces an explicit `INSUFFICIENT_DATA` / failure result. No fallback path may return synthetic, cached-unverified or interpolated data in place of missing provider data. | Tests: provider outage yields explicit failure; static check that no fallback code path references fixtures. |

## Consequences
* Stage 00.2 changes no storage code (the storage engine is explicitly out of scope).
* Stage 01 planning must start with G1–G7 and their tests; Stage 01 acceptance is
  impossible while any item is open.
* `authorize_dataset_use` remains a test/validation primitive until G1–G2 replace its
  role at production boundaries.
