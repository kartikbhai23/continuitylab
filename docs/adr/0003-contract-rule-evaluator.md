# ADR-0003: Contract evaluation — closed declarative rule evaluator, no code execution

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

Behavioural compatibility contracts must be declarative, auditable and safe: contract
files may be shared, imported and stored in repositories, so they must never execute
arbitrary code. Options considered:

1. **Embedded expression language** (e.g. CEL, JSONLogic, JMESPath) — powerful, but
   adds a dependency and still risks complexity/footguns; JSONLogic is code-less but
   its semantics are subtle for wildcard/quantified rules.
2. **Python expressions / eval** — rejected outright (arbitrary code execution).
3. **Closed rule evaluator implemented in-engine** over JSON documents: a small set of
   rule kinds (pattern preservation with capture variables, value comparison, set
   comparison, numeric delta) evaluated by first-party code.

## Decision

Contracts are JSON (`cl-contract/1`) containing rules of four closed kinds and
optional waivers. Evaluation is performed by a first-party, fully tested evaluator
(`src/continuitylab/contracts/`). Semantic queries used by rules are declared
declaratively in the game profile (path/membership patterns), never as code.

## Consequences

- Positive: no code execution from data; every rule kind is exhaustively testable;
  evaluation is deterministic; waivers make intentional changes explicit and auditable.
- Negative: less expressive than a general expression language; genuinely novel
  comparison needs may require adding a rule kind (a deliberate, reviewed change).
- The rule catalogue and evaluation semantics are specified in
  `docs/BEHAVIOUR_CONTRACTS.md`.