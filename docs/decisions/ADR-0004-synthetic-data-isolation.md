# ADR-0004: Provenance and synthetic-data isolation

**Status:** Accepted (Stage 00) · **Date:** 2026-12-09

## Decision
* Every dataset carries `DatasetProvenance` (type, source, id, SHA-256 hash, UTC time, label).
* `SYNTHETIC_FIXTURE` data must be labelled `SYNTHETIC`; provider data must not be.
* `authorize_dataset_use()` permits synthetic data only in the `TEST` run context and only if the policy allows test fixtures; `allow_synthetic_production_data` can never be true.
* Fixtures live only in `tests/fixtures/synthetic/`, named `synthetic_*`; `data/` holds no fixtures.
* No silent substitution: `providers.yaml` locks `allow_silent_synthetic_substitution: false`.
