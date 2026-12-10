# ADR-0005: Strategy registry holds metadata only

**Status:** Accepted (Stage 00) · **Date:** 2026-12-09

## Decision
The registry declares S01–S05 (with variants S02-A/B and S04-A/B/C), their packages,
config files and roadmap stages. Every entry is `NOT_IMPLEMENTED` and
`execution_allowed` is fixed to `False`. No scanner interface or placeholder logic is
defined yet, because the signal and data contracts depend on Stage 01–02 decisions;
inventing them now would pre-empt the full mathematical specification.

## Consequences
Configuration and tests can reference stable strategy IDs today. The scanner
interface will be designed in Stage 02 together with the statistical engine.
