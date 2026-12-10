# DEVELOPMENT_STATUS.md — Live project status

**Last updated:** 2026-12-10T14:10+05:30 (Milestones 2–3 engine complete; API layer landed)
**Updated by:** orchestrator at every verified increment.

Legend: ✅ verified complete · 🚧 in progress · ⏳ pending · ❓ uncertain/needs evidence

## Milestone 1 — Research and foundations

| Item | Status | Evidence |
|---|---|---|
| Environment inspection (Python 3.14.4, Node 24.22, Godot 4.7.2 stable, uv 0.13.13, Blender, FFmpeg, SearXNG) | ✅ | session logs 2026-12-10 |
| Git repository initialised (branch `main`) | ✅ | `git log` |
| Project skeleton + pyproject + venv + dependency install | ✅ | `uv pip install -e .[dev]` succeeded; imports verified |
| Charter, architecture, ADRs 0001–0006, security model, roadmap, contributing, changelog | ✅ | files in repo root and docs/adr |
| Prior-art investigation (docs/PRIOR_ART.md) | ✅ | 322 lines; all four named projects verified against primary sources; handoff in docs/handoffs/research-prior-art.md; commit pending |
| Persistent-memory / checkpointing policy (AGENTS.md + docs/handoffs/) | ✅ | AGENTS.md rule 2 + handoff template + lead.md |
| End-to-end vertical slice | ⏳ | requires Milestones 2–4 components |

## Milestone 2 — Core compatibility engine

| Item | Status | Evidence |
|---|---|---|
| Canonical observation model + canonicalisation | ✅ | core/canonical.py; 9 unit tests |
| Path resolution (wildcards, set paths) | ✅ | core/paths.py; 8 unit tests |
| Comparison + first-divergence detection | ✅ | core/comparison.py; 10 unit tests (incl. identical-failure semantics) |
| Contract schema + closed rule evaluator + waivers | ✅ | contracts/{schema,evaluation,predicates}.py; 17 unit tests |
| Save Museum (immutable fixtures + SQLite metadata + safe import) | ✅ | museum/{database,fixtures,imports}.py; 15 integration tests (tamper detection, zip-slip, traversal) |
| Adapter protocol (envelope, validators) + process supervision + mock adapter | ✅ | adapters/{protocol,process,base}.py; mock adapter exercised by pipeline tests |
| Project config + services layer | ✅ | config.py + services.py; used by all integration tests |
| Run orchestration + reproducibility metadata | ✅ | core/session.py; 9 pipeline integration tests (pass/regression/waived/inconclusive, persistence, fixture immutability) |
| Report generation (markdown/JSON/self-contained HTML) | ✅ | reports/generator.py; commit 2225b5b |
| Reproduction bundle export/inspect/extract | ✅ | reports/bundle.py (zip-slip-safe) |
| Full CLI (init/version/fixture/validate/run/gate/report/bundle/explore/serve) | ✅ | cli/main.py; stable exit codes; 11 CLI integration tests |
| Unit + integration tests (mock adapter) | ✅ | **116 tests passing** (commit pending) |

## Milestone 3 — Exploration and minimisation

| Item | Status | Evidence |
|---|---|---|
| Bounded explorer (BFS, seeds, limits, state-pair dedup, honest outcomes) | ✅ | exploration/explorer.py; 9 integration tests (regression discovery, determinism, max_depth/max_states/timeout, non-reproducibility) |
| Reachability goals | ✅ (as contracts) | Expressed as `value_compare` contracts over state paths; evaluated like any rule (docs/BEHAVIOUR_CONTRACTS.md) |
| Exploration CLI + API job | ✅ | `continuitylab explore`; `POST /api/explore`; exit codes 0/1/3/4 |
| ddmin-style minimisation with fresh-run validation | ✅ | minimisation/minimiser.py; 4 integration tests (local minimum, dependency-aware invalid-skip, honest label); `run --minimise` CLI + API `minimise` flag; stored under `reproducibility["minimisation"]`; shown in reports |
| Reproduction bundle export/import | 🚧 | bundle export exists; minimised-reproduction included in run record/reports |

## Milestone 4 — Godot integration and demonstration game

| Item | Status |
|---|---|
| Adapter protocol spec (docs/ADAPTER_PROTOCOL.md) | ⏳ |
| Engine-side process supervision | 🚧 (adapters/process.py written) |
| Godot reference adapter addon | ⏳ |
| Echoes of Outpost 7 gameplay systems | ⏳ |
| Three versions (1.0/1.1/1.2) as git tags + materialisation script | ⏳ |
| Historical saves captured through gameplay | ⏳ |
| Real-game e2e tests | ⏳ |

## Milestone 5 — Dashboard

| Item | Status | Evidence |
|---|---|---|
| FastAPI routes + jobs + websocket progress | ✅ | api/{app,routes,jobs}.py; thread-safe Database; 11 API integration tests; `serve` CLI |
| React/TS dashboard views | ⏳ | next |
| Accessibility + empty states + error handling | ⏳ | |

## Milestone 6 — Hardening and verification

| Item | Status |
|---|---|
| Malformed-input / cancellation / crash-recovery tests | ⏳ |
| Defect-injection verification | ⏳ |
| Playwright browser acceptance | ⏳ |
| Security review | ⏳ |

## Milestone 7 — Release preparation

| Item | Status |
|---|---|
| Release candidate + install instructions + screenshots | ⏳ |
| CI workflows + release gate | ⏳ |
| Final acceptance vs charter criteria | ⏳ |

## Known uncertainties

- ❓ Python 3.14 compatibility of all dev dependencies (verified: fastapi 0.166,
  pydantic 2.14.4, pytest install cleanly; full suite pending).
- ❓ Playwright browser download size vs available disk (15 GB free) — optional extra.
- ✅ Prior-art question resolved: all four named projects exist and were verified
  (docs/PRIOR_ART.md). Nearest portfolio: KanadeK SaveCompat + Desync Doctor (both
  MIT); patent CN122045036A covers cross-version dual-launch regression (pending,
  presentation-layer comparison). ContinuityLab's positioning is documented in §6
  of PRIOR_ART.md as a hedged absence-of-evidence claim.
- ❓ Godot 4.7.2 headless adapter runtime behaviour (stdin/stdout stdio in exported
  vs editor runs) — to verify in Milestone 4.