# Handoff record: lead (principal architect / orchestrator)

**Owner:** lead
**Updated:** 2026-12-10T15:10+05:30
**Status:** milestones 1–7 complete and verified; public release pending owner approval

## Current objective

All build milestones (engine, Godot demo, API, dashboard, hardening, release prep) are
complete and verified locally (136 tests). Remaining: public GitHub release — which
requires explicit owner approval (AGENTS.md rule 9) — and any owner-requested polish.

## Completed work

- [x] Environment verified: Python 3.14.4, Node 24.22.3, Godot 4.7.2 stable at
  `<private-home>/AI/tools/godot-4.7.2/godot`, uv 0.13.13, Blender, FFmpeg, SearXNG :8888.
- [x] Repo skeleton + git init (branch `main`) + `.gitignore` + pyproject (uv, hatchling).
- [x] Foundational docs: README, PROJECT_CHARTER, ARCHITECTURE, ROADMAP, AGENTS.md
  (incl. mandatory handoff policy), SECURITY, CONTRIBUTING, CHANGELOG, LICENSE (MIT),
  DEVELOPMENT_STATUS.md, ADRs 0001–0006.
- [x] Core engine (commit `a1ccb52`, 53 tests): errors, canonicalisation, paths,
  comparison + first divergence, models, contract predicates/schema/evaluator,
  museum (database/fixtures/imports), adapter protocol + ProcessAdapter + MockAdapter.
- [x] Run orchestration pipeline (commit `7712438`, 79 tests): load/migrate fixtures,
  execute actions on both versions, contract evaluation, waivers, save/reload checks,
  verdicts (pass/regression/waived/inconclusive/error), persistence, fixture immutability.
- [x] Reports + full CLI (commit `2225b5b`, 87 tests): markdown/JSON/self-contained HTML
  reports; reproduction bundles (zip-slip-safe); CLI init/version/fixture/validate/run/
  gate/report/bundle with stable exit codes (0/1/2/3/4).
- [x] Adapter protocol spec + contracts authoring guide (commit `22c300a`):
  docs/ADAPTER_PROTOCOL.md (normative cl_protocol/1), docs/BEHAVIOUR_CONTRACTS.md.
- [x] Local FastAPI API (commit `759c092`, 96 tests): project/versions/fixtures/
  contracts/scenarios/runs/jobs/gate/reports/bundles routes; job manager (ThreadPool);
  websocket progress; thread-safe Database (RLock); `serve` CLI (127.0.0.1).
- [x] Bounded exploration engine (commit `c5c0f7e`, 109 tests): BFS over action space with
  state-pair dedup, seeded deterministic tie-breaking, limits (max_depth/max_states/
  max_actions_per_state/timeout), honest outcomes (complete/partial_limit/partial_timeout/
  failed/non_reproducible), contract evaluation at each state, execution-divergence
  capture; `continuitylab explore` CLI + `POST /api/explore` job.
- [x] ddmin-style minimisation (this increment, 116 tests): fresh-run validation per
  candidate, dependency-aware (precondition-broken candidates → `invalid`, skipped not
  passed), honest "locally minimised (ddmin); not proven globally shortest" label;
  `run --minimise` CLI + API `minimise` flag; result stored under
  `reproducibility["minimisation"]` and rendered in markdown/HTML reports.
- [x] Session bootstrap refactored into reusable `RunOrchestrator.bootstrap_pair`
  (shared by run pipeline and explorer; failure-safe session cleanup); `run_scenario`
  gained a `persist` flag so minimisation candidate runs stay out of the run store.
- [x] **Godot demo game + reference adapter integrated (subagent `godot-game`, task-1 COMPLETE).**
  Verified independently: `tests/e2e/` **12 passed** against real materialised Godot 4.7.2
  builds via the engine's ProcessAdapter + RunOrchestrator. `game/` = Echoes of Outpost 7
  (v1.2, schema 3); `game/history/v1.0` (schema 1) + `v1.1` (schema 2, TWO real regressions:
  scan never unlocked on restore_power; migration erases ren.dialogue flags); v1.2 fixes both.
  `scripts/materialise_versions.sh` + `scripts/capture_fixtures.py`; fixtures in
  `examples/demo-project/fixtures/` (sha256 manifest); `examples/demo-project/continuitylab.json`.
  Full handoff: `docs/handoffs/godot-game.md` (M1 stdin/stdout recipe, M2–M6 evidence).
  NOTE: game/scripts/fixtures first landed in engine commits via `git add -A` (parallel
  subagent); e2e test + demo config + handoff committed in the integration commit.
- [x] **React/TS dashboard built + verified (Milestone 5).** dashboard/ (Vite+React+TS,
  hash routing, plain CSS dark theme, no router/UI deps). Views: Overview, Runs, Run detail
  (regression inspector), state diff viewer, Save Museum, Scenarios, Contracts (live
  validation), Explore (live job progress), Versions, Settings. Built to dashboard/dist,
  served by `serve`. Verified: tests/e2e/test_dashboard.py (skipif no browser) renders all
  views with live data, 0 console/page errors; screenshots inspected visually. API response
  shapes checked against TS interfaces (run detail is a wrapper: summary + `record` +
  `reproducibility_hash`; /api/scenarios returns summaries; job events lack timestamps).
- [x] **Hardening (Milestone 6).** tests/integration/test_process_adapter.py: malformed
  JSON, oversized >16 MiB, crash, hang/timeout, error envelope → typed errors (no hangs).
  Defect injection verified via `demo` + minimisation/pipeline + Godot e2e. Security
  review: SECURITY.md boundaries, safe imports, write-once fixtures, closed evaluator.
  Cancellation documented as a limitation (bounded executor).
- [x] **Release prep (Milestone 7).** `continuitylab demo` self-contained onboarding
  command (+CLI test); README quickstart corrected to real commands; CI
  (.github/workflows/ci.yml: pytest matrix, dashboard build, package build) and release
  gate (.github/workflows/release-gate.yml: gate blocks a regressed candidate + detection
  self-test); docs/RELEASE_PROCESS.md; CHANGELOG updated; `uv build` produces clean
  sdist+wheel. 136 tests passing.

## Modified files

See `git log` — commits `822e66c`, `a1ccb52`, `7712438`, `2225b5b`, `22c300a`, `759c092`,
plus the pending exploration commit. Key new files this increment:
`src/continuitylab/exploration/explorer.py`, `src/continuitylab/api/{app,routes,jobs}.py`,
`tests/integration/test_exploration.py`, `tests/integration/test_api.py`.

## Technical decisions

- ADR-0001..0006 (in `docs/adr/`): Python core; stdio JSON-lines adapter transport;
  closed contract rule evaluator (no code execution); Godot 4 demo game; fixture
  immutability + session isolation; four-layer testing strategy.
- Contract rule kinds: pattern_preservation, value_compare, set_compare, numeric_delta.
- **Reachability goals are expressed as contracts** (value_compare over state paths),
  not a separate schema — reuses the closed evaluator (docs/BEHAVIOUR_CONTRACTS.md).
- **Exploration replays prefixes** (load_save reset + re-execute) rather than relying on
  checkpoint/restore, so it works with any protocol-conformant adapter; dedup keys on the
  canonicalised (baseline_hash, candidate_hash) pair. Checkpoint-based optimisation is a
  documented future path.
- **Exploration honesty:** incomplete outcomes (partial_*/non_reproducible/failed) are
  never presented as proof of absence of regressions; CLI exits 4 for inconclusive.
- API state via module-level `set_app_state` (single-project local app); jobs in a
  ThreadPoolExecutor(max_workers=2) with websocket broadcast.
- uv cache must be redirected inside the workspace (`.uv-cache`) due to sandbox.

## Test results

```
.venv/bin/python -m pytest tests/ -q
136 passed in 10.62s
```
(11 API, 14 CLI, 9 exploration, 4 minimisation, 9 pipeline, 15 museum, 6 process-adapter,
55 unit, 12 Godot e2e, 1 dashboard e2e.)

## Unresolved issues

- Explicit mid-job cancellation is not implemented (bounded ThreadPoolExecutor; documented
  in SECURITY.md/limitations). Add if long-running jobs become a pain point.
- Explorer replay is O(nodes × depth); acceptable at demo scale, optimise with
  checkpoint/restore if real-game exploration gets slow.
- Public GitHub release / package upload requires explicit owner approval (AGENTS.md 9).

## Exact next steps

1. Await owner approval for the public GitHub release / package publication; on approval,
   cut the release per docs/RELEASE_PROCESS.md (bump version, tag, build, upload).
2. Optional polish only on owner request (e.g. job cancellation, checkpoint/restore
   exploration optimisation, additional contract rule kinds).

## Verified vs unfinished

**Verified (136 tests passing):**
- Core engine: canonicalisation, paths, comparison, first divergence, contracts
  (4 rule kinds, waivers), museum (immutable fixtures, tamper detection, safe imports),
  adapter protocol + ProcessAdapter + MockAdapter, run orchestration (all verdicts).
- Reports (markdown/JSON/HTML) + bundles; full CLI with stable exit codes.
- FastAPI API (all resource routes + jobs + websocket + gate + explore + run/minimise);
  `serve`.
- Bounded exploration: regression discovery, deterministic seeding, limit enforcement,
  honest outcomes, non-reproducibility detection.
- ddmin minimisation: local-minimum reduction, dependency-aware invalid-skip, honest
  labelling, report integration.
- **Godot demo game + adapter (verified by lead):** 12 e2e tests pass against real
  Godot 4.7.2 builds — protocol conformance ×3 versions, §6 observation shape, migration
  (v1.1 drops ren.flags / v1.2 preserves), compatibility scenario (v1.0→v1.1 = regression,
  v1.0→v1.2 = pass) under an abilities-never-lost contract.
- **Dashboard (verified by lead):** renders all views with live backend data, 0
  console/page errors (tests/e2e/test_dashboard.py + visual screenshot inspection).
- **Hardening + release prep (verified by lead):** process-adapter robustness tests,
  `demo` command, CI + release-gate workflows, RELEASE_PROCESS.md, clean `uv build`.

**Unfinished:** public release (owner approval). All build milestones complete.