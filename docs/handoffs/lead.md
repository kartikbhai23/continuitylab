# Handoff record: lead (principal architect / orchestrator)

**Owner:** lead
**Updated:** 2026-12-10T13:08+05:30
**Status:** in progress

## Current objective

Milestone 1→2: build the core compatibility engine (canonicalisation, comparison,
contracts, museum, adapter protocol, session orchestration, reports), then Godot
integration + demo game, dashboard, hardening, release prep.

## Completed work

- [x] Environment verified: Python 3.14.4, Node 24.22.3, Godot 4.7.2 stable at
  `<private-home>/AI/tools/godot-4.7.2/godot`, uv 0.13.13, Blender, FFmpeg, SearXNG :8888.
- [x] Repo skeleton + git init (branch `main`) + `.gitignore` + pyproject (uv, hatchling).
- [x] Foundational docs: README, PROJECT_CHARTER, ARCHITECTURE, ROADMAP, AGENTS.md
  (incl. mandatory handoff policy), SECURITY, CONTRIBUTING, CHANGELOG, LICENSE (MIT),
  DEVELOPMENT_STATUS.md, ADRs 0001–0006.
- [x] Core engine modules written + unit-tested (53 tests passing):
  - `core/errors.py` (error hierarchy + exit codes)
  - `core/canonical.py` (canonicalisation, state hashing, set paths)
  - `core/paths.py` (wildcard path resolution)
  - `core/comparison.py` (diff trees, first divergence)
  - `core/models.py` (Observation, GameProfile, VersionRef, Scenario, RunRecord…)
  - `contracts/predicates.py` (pattern matcher with capture variables, conjunction semantics)
  - `contracts/schema.py` (cl-contract/1: 4 rule kinds + waivers)
  - `contracts/evaluation.py` (closed evaluator + waiver application)
  - `museum/database.py` (SQLite metadata)
  - `museum/fixtures.py` (write-once hash-verified fixture store)
  - `museum/imports.py` (path traversal + zip-slip protection)
  - `adapters/protocol.py` (cl_protocol/1 envelope + validators)
  - `adapters/base.py` (AdapterClient interface + MockAdapter)
- [x] CLI entry point verified (`continuitylab hello`).

## Modified files

See `git log` — commits `822e66c` (foundations) and `a1ccb52` (core engine).

## Technical decisions

- ADR-0001..0006 (in `docs/adr/`): Python core; stdio JSON-lines adapter transport;
  closed contract rule evaluator (no code execution); Godot 4 demo game; fixture
  immutability + session isolation; four-layer testing strategy.
- Contract rule kinds: pattern_preservation (capture-variable patterns), value_compare
  (cross/literal forms, concrete paths only), set_compare (concrete list paths),
  numeric_delta (wildcard skeleton pairing + exclude_skeletons).
- uv cache must be redirected inside the workspace (`.uv-cache`) due to sandbox.

## Test results

```
.venv/bin/python -m pytest tests/unit/ -q
53 passed in 0.11s
```

## Unresolved issues

- Research subagent (agent-1) still running on docs/PRIOR_ART.md; must be briefed on
  the handoff policy (docs/handoffs/research-prior-art.md).
- Python 3.14 + all dev deps verified only for the installed set; re-verify on changes.
- Disk: 15 GB free — avoid large downloads (Playwright browsers optional).

## Exact next steps

1. Write `adapters/process.py` (supervised subprocess adapter client).
2. Write `core/session.py` (GameSession + RunOrchestrator) and integration tests with MockAdapter.
3. Write `reports/` (Markdown/JSON/HTML regression reports + export bundles).
4. Write `config.py` (project config) + CLI commands (init/version/fixture/contract/run).
5. Adapter protocol doc (`docs/ADAPTER_PROTOCOL.md`) + contracts doc (`docs/BEHAVIOUR_CONTRACTS.md`).
6. Delegate Godot game + adapter to a subagent (brief includes handoff policy); review/integrate.
7. FastAPI + dashboard; exploration + minimisation; hardening; release prep.

## Verified vs unfinished

**Verified:** unit tests for canonicalisation, paths, comparison, pattern matching,
contract evaluation, waivers; CLI entry point; dependency install.
**Unfinished:** process adapter, session orchestration, reports, config/CLI, museum
tests, API, dashboard, exploration, minimisation, Godot game, e2e tests.