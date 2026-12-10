# ContinuityLab — Roadmap

**Updated:** 2026-12-10 · See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for the live status.

## Milestone 1 — Research and foundations ✅ (in progress)

- [x] Inspect available development tools (Python 3.14, Node 24, Godot 4.7.2, uv, Blender, FFmpeg).
- [x] Initialise Git repository, project skeleton, dependency management (uv + pyproject).
- [x] Project charter, architecture, ADRs, acceptance criteria.
- [ ] Prior-art investigation → `docs/PRIOR_ART.md` (delegated, in progress).
- [ ] End-to-end vertical slice: one historical save, one real action in two game
      versions, detection of an intentional regression, displayed evidence.

## Milestone 2 — Core compatibility engine

- [ ] Canonical observation model + comparison + first-divergence detection.
- [ ] Contract schema + closed rule evaluator + waivers.
- [ ] Save Museum: immutable fixtures, SQLite metadata, safe imports.
- [ ] Run orchestration, reproducibility metadata, report generation.
- [ ] Unit + integration tests (mock adapter).

## Milestone 3 — Exploration and minimisation

- [ ] Bounded explorer: deterministic seeds, limits, state dedup, honest outcomes.
- [ ] Reachability goals for continuations.
- [ ] ddmin-style regression minimisation with fresh-run validation and dependency awareness.
- [ ] Export/import of reproduction bundles (traversal-safe).

## Milestone 4 — Godot integration and demonstration game

- [ ] Adapter protocol specification + engine-side process supervision.
- [ ] Godot reference adapter addon (GDScript).
- [ ] Echoes of Outpost 7: exploration, inventory, crafting, energy, NPCs, dialogue,
      quests, locked sectors, persistent world state, versioned saves.
- [ ] Three versions (1.0 / 1.1 with documented regressions / 1.2 corrected) as git tags.
- [ ] Historical saves captured through actual gameplay.
- [ ] Real-game e2e tests.

## Milestone 5 — Dashboard

- [ ] FastAPI resource routes + job model + websocket progress.
- [ ] React/TS dashboard: overview, versions, museum, scenarios, contract editor,
      live exploration, regression inspector, timeline, state diff, reproduction
      viewer, report export, settings/diagnostics.
- [ ] Accessibility, keyboard navigation, empty states, error handling.

## Milestone 6 — Hardening and verification

- [ ] Malformed-input tests, cancellation, crash recovery, security review.
- [ ] Defect-injection verification of the test suite.
- [ ] Playwright browser acceptance tests.
- [ ] Fix all findings; update LIMITATIONS.md.

## Milestone 7 — Public release preparation

- [ ] Versioned release candidate, installation instructions, screenshots.
- [ ] Sample projects, checksums, GitHub Actions workflows, release gate.
- [ ] Final acceptance against the charter criteria; owner approval for publication.

## Explicitly out of scope (for now)

- Automatic game understanding without integration work.
- Cloud/multiplayer analysis, telemetry, external AI services.
- Windows-specific installer polish (design is cross-platform-conscious; CI covers Linux).
## Internal maintenance backlog (maintainer-executed)

Per the autonomous-maintenance policy, these tasks are executed by maintainer
agents and tracked here and in DEVELOPMENT_STATUS.md; they are not recruited
through GitHub labels. Public records: issues #1–#4 (recruitment labels
removed; kept open as suggestion records). Issue-resolution report:
`docs/ISSUE_RESOLUTION_0.1.1.md`.

- [ ] #1 — Worked examples for all four contract rule kinds in
      `docs/BEHAVIOUR_CONTRACTS.md`.
- [ ] #2 — Surface waiver approver, timestamp and reason on the dashboard run
      detail (currently only the waiver id is shown).
- [ ] #3 — Integration tests for gate behaviour with waived violations.
- [ ] #4 — Example project demonstrating the waiver approval workflow.
