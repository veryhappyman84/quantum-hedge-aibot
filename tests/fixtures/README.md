# Test fixtures

Every fixture in this directory is **synthetic** and exists only to exercise
code paths in tests. Nothing here is market data.

Rules (enforced by `tests/security/test_synthetic_fixtures.py`):

* Fixtures live under `tests/fixtures/synthetic/` and their file names start with `synthetic_`.
* Each fixture carries a `provenance` block with `data_type: SYNTHETIC_FIXTURE`
  and a label containing `SYNTHETIC`.
* `dataset_hash` is the SHA-256 of the canonical JSON of the `data` block.
* Synthetic fixtures may only be authorised in the `TEST` run context
  (`quantum_hedge.core.provenance.authorize_dataset_use`).
