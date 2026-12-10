# AGENTS.md — Rules for AI agents and contributors

This repository is **QUANTUM HEDGE AI**, a multi-asset quantitative **research** engine.
It runs **exclusively in `RESEARCH_ONLY` mode**. These rules are binding for every
human or AI contributor.

## 0. Before any work

1. Read `docs/specifications/TECHNICAL_SPECIFICATION_V1.0.md`, this file, `ROADMAP.md`
   and `OPEN_ISSUES.md`.
2. Inspect the repository state (`git status`, current branch, recent commits).
3. Work only on the stage the owner has approved. **Stop after each stage** and wait
   for explicit owner approval before starting the next one.
4. Plan first, define the tests, then implement. Document decisions in
   `docs/decisions/` (ADR format).

## 1. Absolute prohibitions

- No real orders, order routing, broker trading permissions, execution endpoints or
  real-money management — not even disabled, stubbed or behind a flag.
- No identifiers such as `submit_order`, `place_order`, `cancel_order`,
  `execute_trade`, `broker_client` in `src/` (enforced by `tests/security`).
- No broker SDKs (ib_insync, alpaca, ccxt, …) and no network client libraries in
  `src/` until a stage explicitly approves a read-only data adapter.
- No paid data subscriptions without owner approval.
- No AI modification of numerical results, data, parameters or risk limits.
- No secrets in the repository. Use environment variables; `.env` is git-ignored.
- No fabricated data. Synthetic data is allowed **only** as explicitly labelled test
  fixtures under `tests/fixtures/synthetic/` and only in the `TEST` run context.
  Never silently substitute synthetic data for provider data.
- No silent parameter changes. Any change to a shipped configuration value requires
  owner approval, a `CHANGELOG.md` entry and an update to
  `tests/regression/test_spec_parameters.py`.
- Never bypass, skip, weaken or delete a failing test to make CI pass.
- No force-push, history rewrites or merges to `main` without owner confirmation.

## 2. Engineering standards

- Python 3.12, dependencies managed only with `uv`; `uv.lock` is committed and CI
  installs with `uv sync --locked`. Poetry and pip-tools are not used.
- Add a dependency only in the stage that needs it.
- Typed interfaces everywhere; `mypy --strict` must pass.
- Strict Pydantic v2 models (`extra="forbid"`, `strict=True`, `frozen=True`).
- Deterministic calculations; seeds are configuration, not code.
- Versioned configuration: every YAML file carries `config_version`, which must equal
  `project.version` in `config/system.yaml`.
- UTC internally; `America/New_York` for session logic.
- Fail closed: unknown keys, unknown files, unknown `QH_*` variables and any attempt
  to enable execution raise errors.
- Statistical arbitrage is not risk-free arbitrage. Scores are not probabilities.
- `null` means unavailable, never zero.

## 3. Required checks before every commit

```bash
uv sync --locked
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest --cov
uv run quantum-hedge validate-config
```

Run the applicable unit, integration, regression, property and security tests.
Record **actual** results. A check that did not run is `NOT_RUN` or `PENDING_CI`,
never `PASSED`.

## 4. Documentation duties

- Update `CHANGELOG.md` for every change.
- Record unresolved questions in `OPEN_ISSUES.md`; do not invent production inputs.
- Each stage ends with `docs/STAGE_XX_ACCEPTANCE.md`.

## 5. Git workflow

- One branch per stage: `stage/NN-<name>`.
- Conventional commit messages (`feat(stage-NN): …`, `docs(stage-NN): …`).
- Push the stage branch and open a Pull Request; the owner merges.
