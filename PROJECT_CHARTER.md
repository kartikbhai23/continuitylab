# ContinuityLab — Project Charter

**Version:** 0.1.0 (draft, under active development)
**Date:** 2026-12-10
**Status:** Approved for implementation

## 1. Problem statement

Game updates routinely break existing player saves in ways that structural load
validation cannot detect. A save can migrate and load successfully while the
player silently loses quest progression, abilities, regions, items, or the ability
to finish what they started. Existing save-compatibility tooling verifies that
saves *load*; it does not verify that gameplay *continues correctly*.

ContinuityLab investigates the continuation: it runs equivalent semantic gameplay
actions against a baseline version and a candidate version from the same historical
save, compares structured observations against declared behavioural contracts, and
produces reproducible, human-readable regression evidence.

## 2. Target users

- Independent game developers and small studios shipping updates to existing saves.
- QA engineers responsible for save-compatibility across engine/game updates.
- Modders and tool authors who need objective compatibility evidence.

## 3. Goals

1. Detect behavioural regressions introduced by game updates when historical saves
   are loaded into newer versions.
2. Distinguish intentional gameplay changes from unintended regressions via
   explicit, reviewed behavioural contracts and waivers.
3. Produce reproducible, minimised, human-readable regression evidence.
4. Provide an engine-agnostic adapter protocol; ship and validate a Godot 4
   reference adapter and demonstration game.
5. Run entirely locally: no telemetry, no external AI services, no accounts.

## 4. Non-goals

- Automatic understanding of arbitrary games without integration work.
- Proving a game bug-free; exploration is bounded and completeness is reported
  honestly.
- Replacing engine-native save migration tooling; ContinuityLab tests the
  *continuation*, not the migration mechanics themselves.
- Cloud services, multiplayer telemetry, or any networked analysis.
- Modifying production player saves; fixtures are immutable copies.

## 5. Core invariants

- **Immutability:** historical save fixtures are never modified in place; all
  migrations and experiments operate on temporary copies.
- **Determinism:** exploration and comparison are deterministic given the same
  inputs and seed; non-reproducible outcomes are reported as such, never hidden.
- **Honesty:** incomplete exploration is reported as incomplete; local minimisation
  is never presented as a proven global minimum.
- **Trust boundary:** imported fixtures, scenarios and bundles are untrusted data;
  they never supply executable commands; path traversal and unsafe archives are
  rejected; user-supplied game executables are launched only with explicit
  configuration and documented warnings.
- **Local-first:** all services bind to localhost by default; no data leaves the
  machine.

## 6. Deliverables

| Component | Description |
|---|---|
| Compatibility engine | Scenarios, fixtures, observations, contracts, comparison, reports |
| Adapter protocol | Versioned JSON messages; Godot 4 reference adapter |
| Exploration | Bounded, deterministic, state-deduplicated traversal |
| Minimisation | Failure-preserving action-sequence reduction |
| Save Museum | Immutable hashed fixtures with compatibility history |
| Dashboard | Local web app for investigation workflows |
| CLI + gate | Scriptable workflows, stable exit codes, CI release gate |
| Demo game | Echoes of Outpost 7 with three versions and captured saves |

## 7. Acceptance criteria (release gate)

1. Software installs from documented instructions.
2. A new user can run the included demonstration without private credentials.
3. The stable baseline passes its defined contracts.
4. Known regressions in the candidate game are detected.
5. Regression evidence can be reproduced from an exported scenario.
6. Corrected game versions pass previously failing contracts.
7. Bounded or inconclusive exploration is reported accurately.
8. Historical saves remain unchanged after any run.
9. The dashboard displays genuine engine results.
10. The CLI and automated release gate function correctly.
11. Automated tests and real-game tests pass.
12. Security limitations are explicitly documented.
13. Release artifacts contain no private paths, credentials or user data.
14. The project is ready for independent developer review.

## 8. Constraints and environment

- Python 3.11+ core; FastAPI local API; TypeScript/React dashboard; SQLite
  metadata; Godot 4 + GDScript demo game and adapter; pytest; Playwright for
  browser acceptance tests. Deviations are documented in ADRs.
- Offline operation after install; reproducible dependency installation.
- One active inference slot in the development environment; subagent work is
  coordinated, not maximally parallel.

## 9. Governance

- Architecture decisions are recorded as ADRs in `docs/adr/`.
- `DEVELOPMENT_STATUS.md` records what is completed, tested, uncertain and
  out of scope. It is updated at every verified milestone.
- Nothing is published externally without explicit owner approval.