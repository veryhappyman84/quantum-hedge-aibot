# ADR-0001: RESEARCH_ONLY enforced in depth

**Status:** Accepted (Stage 00) · **Date:** 2026-12-09

## Context
The specification forbids real orders, broker trading permissions, execution endpoints
and real-money management. A single configuration flag is too easy to flip.

## Decision
Enforce the contract in independent layers: schema (`Literal`/`DisabledFlag`),
hardened YAML parsing, rejection of unknown `QH_*` environment variables, a runtime
guard (`assert_research_only`), *absence* of execution code verified by AST-based
security tests, and a locked-down container. No execution interface exists even in
disabled form.

## Consequences
* Enabling execution would require deliberate code, schema and test changes — visible in review.
* Security tests will fail if order/broker identifiers or broker/network libraries appear in `src/`.
* Stage 01 read-only data adapters will need an explicit, reviewed exception for network clients.
