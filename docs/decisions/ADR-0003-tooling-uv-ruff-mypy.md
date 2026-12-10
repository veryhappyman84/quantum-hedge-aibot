# ADR-0003: Tooling — uv, Ruff, mypy strict, pytest, Hypothesis

**Status:** Accepted (Stage 00, approved by owner) · **Date:** 2026-12-09

## Decision
* Python 3.12 (`requires-python >=3.12,<3.13`, `.python-version`).
* `uv` with committed `uv.lock`; CI runs `uv lock --check` and `uv sync --locked`. Poetry and pip-tools are not used.
* Build backend: hatchling (src layout).
* Ruff for lint (broad rule set incl. bandit `S`, `ANN`, `DTZ`) and formatting; line length 100.
* mypy `--strict` with the Pydantic plugin over `src` and `tests`.
* pytest with `--strict-markers`, warnings as errors, coverage gate 90 % (branch coverage).
* Hypothesis for property-based tests.
* Later-stage libraries are added only in the stage that needs them.
