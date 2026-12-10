# ContinuityLab — Architecture

**Version:** 0.1.0 · **Date:** 2026-12-10 · **Status:** Living document

This document describes the system architecture, module boundaries, data flow and
the key design decisions. Decisions with significant trade-offs are recorded as
ADRs in [`docs/adr/`](docs/adr/).

## 1. System overview

```
┌──────────────────────────────── ContinuityLab (local) ────────────────────────────────┐
│                                                                                       │
│  CLI / Dashboard ──▶ FastAPI local API ──▶ Orchestration services                     │
│                                              │                                        │
│              ┌───────────────────────────────┼──────────────────────────────┐         │
│              ▼                               ▼                              ▼         │
│      Compatibility engine          Exploration engine              Minimisation       │
│      (scenarios, contracts,        (bounded traversal,             (ddmin-style       │
│       comparison, reports)          state dedup)                    reduction)        │
│              │                               │                              │         │
│              ▼                               ▼                              ▼         │
│      Save Museum (SQLite + immutable fixture store, write-once, hash-verified)        │
│              │                                                                       │
│              ▼                                                                       │
│      Adapter layer: protocol messages (versioned JSON over stdio)                    │
│              │                                                                       │
└──────────────┼──────────────────────────────────────────────────────────────────────┘
               ▼
   ┌─────────────────────┐        ┌─────────────────────┐
   │ Baseline game proc  │        │ Candidate game proc │   (isolated subprocesses,
   │ (e.g. Godot v1.0)   │        │ (e.g. Godot v1.1)   │    temp working dirs)
   └─────────────────────┘        └─────────────────────┘
```

The engine never interprets game internals. Games integrate through the **adapter
protocol**: a game-side adapter process that speaks versioned JSON messages over
stdio and exposes semantic actions, state observation, save loading/migration and
lifecycle operations. The reference adapter is written for Godot 4 (GDScript) and
ships with the demonstration game.

## 2. Repository layout

```
continuitylab/
├── src/continuitylab/          # Python package (the product)
│   ├── core/                   # models, canonicalisation, comparison, sessions
│   ├── contracts/              # contract schema, predicate evaluation, waivers
│   ├── museum/                 # fixture store, SQLite metadata, safe imports
│   ├── adapters/               # protocol, process supervision, adapter registry
│   ├── exploration/            # bounded explorer, state dedup, policies
│   ├── minimisation/           # failure-preserving sequence reduction
│   ├── reports/                # regression reports, export bundles
│   ├── api/                    # FastAPI app + routes + websocket progress
│   ├── cli/                    # click-based CLI
│   └── config.py               # project configuration, paths, trust settings
├── tests/                      # unit / integration / e2e (pytest)
├── dashboard/                  # React + TypeScript + Vite web app
├── game/                       # Echoes of Outpost 7 (Godot 4 project)
│   └── echoes-of-outpost-7/    #   includes the reference adapter addon
├── docs/                       # PRIOR_ART, ADAPTER_PROTOCOL, BEHAVIOUR_CONTRACTS,
│   └── adr/                    #   TESTING, LIMITATIONS, RELEASE_PROCESS, ADRs
├── examples/demo-project/      # ready-to-run demo project definition
├── scripts/                    # version materialisation, fixture capture helpers
└── .github/workflows/          # CI + release compatibility gate
```

## 3. Core data model

All models are strict (pydantic v2), versioned by a `*_schema` discriminator, and
validated at every trust boundary (files on disk, adapter messages, API input).

### 3.1 Project configuration (`continuitylab.json`)

Declares the project id, data directory, registered game versions (each with an
adapter launch specification), contract set location and gate requirements.
Contains no secrets and no machine-specific absolute paths (paths are relative to
the project directory).

### 3.2 Game version (`VersionRef`)

```json
{
  "version_id": "outpost7-1.1",
  "game_id": "echoes-of-outpost-7",
  "label": "Echoes of Outpost 7 v1.1 (candidate)",
  "adapter": "godot",
  "launch": {"command": ["<godot>", "--path", "<build dir>", "--headless"],
             "env": {}, "timeout_seconds": 60},
  "metadata": {"build_hash": "...", "notes": "..."}
}
```

Launch commands reference paths relative to the project or resolved through
configuration; the engine documents that launching user-supplied executables is a
trust decision made by the project owner (see SECURITY.md).

### 3.3 Save fixture (Save Museum)

- **Storage:** `museum/fixtures/<fixture_id>/<sha256>.bin`, written once, marked
  read-only. Re-import of the same hash is idempotent; a different file under the
  same id is rejected.
- **Metadata (SQLite):** fixture id, game version, save schema version, description,
  gameplay tags, capture provenance (how it was captured), created timestamp,
  sha256, validation status, compatibility history references.
- **Read path:** hash is verified on every access; tampering raises an error.
- **Usage:** runs copy the fixture into a per-run temporary working directory.
  Migrations and experiments never touch the museum.

### 3.4 Scenario

A scenario binds: a fixture reference, an ordered list of **semantic actions**
(`{action_id, params}` as defined by the game's adapter-declared action catalog),
optional exploration settings, and the contract set to evaluate. Scenarios are
plain JSON files, validated strictly, and are untrusted data on import.

### 3.5 Observation (canonical)

Games emit observations in a canonical form; the engine canonicalises again
(deterministic key order, normalised numbers, stable set ordering) before hashing
or comparison:

```json
{
  "schema": "cl-observation/1",
  "state_hash": "sha256 of canonical observations",
  "observations": {
    "quests":   {"q_reactor": {"status": "completed", "stage": 3}},
    "inventory":{"items": {"scrap": 12, "coil": 3}},
    "abilities":{"unlocked": ["override", "scan"]},
    "world":    {"regions": {"lab": {"accessible": true}}, "reactor_online": true},
    "npc":      {"dialogue": {"ren": {"stage": 2}}},
    "energy":   {"current": 40, "max": 100}
  }
}
```

Observation categories are declared by the game profile; the engine treats them as
opaque structured data except for canonicalisation and contract path evaluation.

### 3.6 Game profile

Declared by the adapter at `hello` (or shipped as `cl-game-profile/1`): game id,
observation schema, **semantic query definitions** (declarative path/membership
patterns used by contracts), and the **action catalog** (action ids, parameter
schemas, preconditions). Queries and actions are data, never code.

## 4. Adapter protocol (summary)

Full specification: [`docs/ADAPTER_PROTOCOL.md`](docs/ADAPTER_PROTOCOL.md).

- **Transport:** subprocess stdio, newline-delimited JSON (one message per line).
- **Envelope:** `{"cl_protocol": 1, "type": "request|response|event", "id", "method"|"event", "params"|"result"|"data", "ok", "error"}`.
- **Lifecycle:** `hello` (identity + capabilities) → `health` → `load_save` /
  `migrate_save` → `enumerate_actions` → `observe_state` → `execute_action`* →
  optional `checkpoint`/`restore_checkpoint` → `terminate`.
- **Supervision:** bounded startup and per-request timeouts; the engine kills and
  cleans up timed-out or crashed adapters; all session state lives in a per-run
  temporary directory that is removed afterwards.
- **Validation:** every message is validated against strict pydantic models on the
  engine side; adapters validate inbound messages themselves. Unknown methods and
  malformed payloads produce structured errors, never crashes.

## 5. Compatibility engine

### 5.1 Run pipeline

1. Resolve scenario → fixture, actions, contracts, versions.
2. Create isolated session workdir; copy fixture (hash-verified).
3. Start baseline adapter; `hello`; `load_save` (temporary copy).
4. Start candidate adapter; `hello`; `migrate_save` then `load_save`.
5. Execute the scenario action sequence on both sides; after each action collect
   `observe_state` (canonical observations + state hash).
6. Compare: per-step observation alignment → **first meaningful divergence**;
   full-document diff tree.
7. Evaluate contracts against baseline vs candidate observations. Save/reload
   drift is recorded in reproducibility metadata but, by design, never affects
   contract verdicts (see §5.3).
8. Classify each violated rule: `regression` or `waived_intentional_change`.
9. Persist run record (SQLite + `runs/<run_id>/` JSON artifacts) and generate
   reports.

### 5.2 Comparison semantics

- Observations are compared after canonicalisation; float values must be declared
  integral or compared with explicit tolerance in contract rules (no silent
  epsilon in raw diff — raw diff reports exact canonical values).
- **First divergence:** the earliest action step at which the canonical state hash
  differs between versions, or at which a contract rule first fires. Both versions'
  observations at that step are recorded with the action that caused it.
- Diff trees mark added/removed/changed nodes with stable paths.

### 5.3 Reproducibility metadata

Every run records: tool version, configuration hash, fixture hashes, adapter
`hello` payloads (engine/game versions, capabilities), seeds, timestamps, action
sequence, and per-step observation hashes. Save/reload drift detected by the
optional post-run reload check is recorded here as informational metadata only:
contract verdicts are decided on live observations, so drift can never flip a
verdict (deliberate design decision, RELEASE_AUDIT F-9). Reports include a reproduction recipe
(versions + fixture + actions) sufficient to re-execute the investigation.

## 6. Behavioural contracts

Full specification: [`docs/BEHAVIOUR_CONTRACTS.md`](docs/BEHAVIOUR_CONTRACTS.md).

Contracts are declarative JSON (`cl-contract/1`) containing rules and optional
waivers. **No arbitrary code execution**: rules are evaluated by a small, closed
evaluator over JSON documents.

Rule kinds:

| Kind | Purpose | Example |
|---|---|---|
| `pattern_preservation` | Structural match in baseline must match in candidate (with capture variables) | completed quests stay completed |
| `value_compare` | Comparison operator over baseline/candidate paths | energy max unchanged |
| `set_compare` | superset / subset / equal / disjoint over list paths | unlocked abilities never lost |
| `numeric_delta` | candidate − baseline within tolerance | inventory quantities preserved |

Each rule has `rule_id`, `severity` (`regression`/`warning`/`info`), rationale.
**Waivers** suppress specific rules with justification, approver and date, making
intentional changes explicit and auditable. Contract files are validated against
their schema before use; invalid contracts fail the run with precise errors.

## 7. Exploration engine

Bounded traversal of the action space from a loaded save state:

- **Inputs:** session (loaded state), action catalog with preconditions, limits
  (`max_depth`, `max_states`, `max_actions_per_state`, wall-clock `timeout_seconds`),
  deterministic seed.
- **Traversal:** breadth-first over action sequences; each resulting state is
  canonicalised and hashed; visited states are not re-expanded (dedup); action
  ordering uses the seed for deterministic tie-breaking.
- **Evaluation:** contracts are evaluated at each newly discovered state
  (baseline observations fixed; candidate observations evolving), and reachability
  goals ("can quest X still be completed / region Y reached?") can be declared.
- **Honest outcomes:** the explorer reports one of
  `complete` (frontier exhausted within limits), `partial_limit` (a limit was hit),
  `partial_timeout`, `failed` (execution error), `non_reproducible` (a revisited
  state's hash changed between observations). Incomplete exploration is never
  presented as proof of absence of regressions.
- **Progress:** events are streamed to the API/dashboard (websocket) and logs.

## 8. Regression minimisation

Given a failing action sequence and its failure predicate (violated rule(s) +
observation comparison), the minimiser performs ddmin-style reduction:

1. Candidate subsequences are generated (complements, halves, single removals).
2. Each candidate is validated in a **fresh isolated run**: load fixture in the
   candidate version, execute the candidate sequence, evaluate the predicate.
3. Candidates whose actions become invalid (precondition failures caused by
   removal) are rejected as *invalid*, not as passes — dependency awareness.
4. The process terminates at a locally minimal sequence; the report labels it
   "locally minimised (ddmin); not proven globally shortest".
5. The minimised reproduction is stored with the run and exportable.

## 9. Save Museum service

See §3.3. Additional responsibilities: fixture validation against the declared
game version (optional), compatibility history per (fixture, candidate version),
and export of fixture bundles for sharing (hash-manifested, traversal-safe).

## 10. Local API and dashboard

- **FastAPI** app binds `127.0.0.1` by default (configurable, documented).
- REST resources mirror the domain: projects, versions, fixtures, scenarios,
  contracts, runs, exploration, minimisation, regressions, reports, settings,
  diagnostics. Long operations (runs, exploration) are jobs with status endpoints;
  exploration streams progress over websocket.
- **Dashboard** (React + TypeScript + Vite) is served as static build output by
  the API process in production mode; in development it runs against the API via
  proxy. Views: overview, version comparison, Save Museum, scenario management,
  contract editor (with live validation), live exploration, regression inspector,
  side-by-side timeline, state diff viewer, reproduction viewer, report export,
  settings/diagnostics.
- All dashboard data comes from the engine; no placeholder views.

## 11. CLI and automation

`continuitylab` (click) top-level commands: `init`, `hello`, `version`,
`fixture`, `validate` (subcommands `contract`, `scenario`), `run` (with
`--minimise` for ddmin reduction of failing sequences), `explore`, `gate`,
`report`, `bundle`, `serve`, `demo`. Stable exit codes:

| Code | Meaning |
|---|---|
| 0 | Success / all required contracts pass |
| 1 | Regression detected (gate failure) |
| 2 | Usage or input validation error |
| 3 | Execution or environment error |
| 4 | Inconclusive (bounded exploration did not conclude) |

`--json` emits machine-readable output on stdout for scripting. The **release
gate** (`continuitylab gate`) executes configured compatibility requirements and
fails the release when they are violated; a GitHub Actions workflow wraps it.

## 12. Demonstration game (Echoes of Outpost 7)

A Godot 4.7 top-down sci-fi exploration RPG: an abandoned research outpost on a
distant moon. Systems: sector exploration and movement, inventory, resource
collection, crafting, equipment/abilities, suit energy management, NPC dialogue
with branching, quest progression, locked/unlocked sectors, environmental
interactions, persistent world state, versioned save/load with schema migration.

Three buildable versions are maintained as git tags of the game project:

- **v1.0** — stable baseline.
- **v1.1** — candidate containing deliberately documented regressions (quest
  progression, inventory semantics, crafting outcomes, world-state migration,
  save/reload drift) plus legitimate changes.
- **v1.2** — corrected build resolving the regressions, with explicitly approved
  intentional changes.

Historical saves are captured through actual gameplay via the adapter's action
interface (scripted capture sessions), stored in the demo project's Save Museum.
`scripts/materialise_versions.sh` produces the three runnable builds from git tags
so the engine can launch each version in isolation.

## 13. Security architecture

See [SECURITY.md](SECURITY.md). Summary of boundaries:

1. **Untrusted data:** fixtures, scenarios, contracts, export bundles — validated
   strictly; path traversal and unsafe archive members rejected; never executed.
2. **Trusted executables:** game binaries are launched only from project
   configuration written by the project owner; the trust boundary is documented.
3. **Local services:** localhost binding by default; no telemetry; no external
   calls at runtime.
4. **Isolation:** each run gets a temporary working directory; adapters are
   supervised with timeouts; museum files are read-only and hash-verified.

## 14. Technology choices (summary)

| Concern | Choice | Rationale / ADR |
|---|---|---|
| Core language | Python 3.11+ | Ecosystem for testing/API; ADR-0001 |
| API | FastAPI + uvicorn | Async, typed, local-first |
| Validation | pydantic v2 | Strict models at every boundary |
| Metadata | SQLite (stdlib) | Zero-setup local persistence |
| Dashboard | React + TS + Vite | Component model, type safety |
| Game/adapter | Godot 4.7 + GDScript | Installed engine; ADR-0004 |
| Tests | pytest (+ Playwright optional) | ADR-0006 |
| Packaging | hatchling + uv | Reproducible installs |

## 15. Known algorithmic limitations (documented, not fixed)

These edges were found by adversarial review (RELEASE_AUDIT F-20/F-21) and are
deliberately documented rather than fixed, to keep the rule engine small and
auditable. None affects the demo game or the gate's declared requirements.

Canonicalisation and evaluation:

1. Mixed-type dict keys that stringify alike (e.g. `1` and `"1"`) collide in
   canonical form; the later key wins.
2. Integral-float normalisation treats `1e15` inconsistently with smaller
   integral floats at the precision boundary.
3. Extremely deep nesting can raise `RecursionError` instead of a typed error.
4. A dead `_canonical_value` helper with divergent semantics remains in the
   module (no caller).
5. `exclude_skeletons` is ineffective for list-shaped collections (skeletons
   are only stripped from dict-shaped values).

Exploration and verdicts:

6. Warning-severity violations are evaluated but not surfaced in the run
   verdict (only `regression` severity can fail a run).
7. An empty action catalog yields outcome `complete` (vacuous completeness);
   callers should treat `max_depth_reached == 0` with no actions as inconclusive.
8. The `error` verdict is unreachable through `run_scenario`'s return path
   (errors surface as exceptions or `failed` outcomes).

Contract semantics (documented mismatches with BEHAVIOUR_CONTRACTS.md):

9. Single-element pattern lists are not implemented as list patterns.
10. `value: null` literals are inexpressible (schema rejects null values).
11. `numeric_delta` compares only baseline-matched paths; candidate-side
    extras are ignored.
12. `set_compare` collapses duplicates (true set semantics).
13. A transient violation that clears by the final observation yields `pass`
    with a recorded contract divergence.
14. The explorer prunes dead-end prefixes; a violation reachable only through a
    failing prefix is not discovered.
15. Duplicate `waiver_id`s are accepted by the schema.
16. A bare `"$"` path is accepted as an empty-name capture.
