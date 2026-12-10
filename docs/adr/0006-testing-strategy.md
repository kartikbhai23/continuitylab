# ADR-0006: Testing strategy

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

The product makes detection claims; its own credibility depends on tests that verify
real behaviour rather than mocks of itself. The brief requires real-game tests, not
only synthetic mocks, plus defect injection to prove tests detect failures.

## Decision

A four-layer test strategy (detailed in `docs/TESTING.md`):

1. **Unit tests** — pure logic: canonicalisation, comparison, contract evaluation,
   waivers, fixture hashing/immutability, safe import, exploration determinism and
   limits, minimisation correctness, report rendering.
2. **Integration tests** — engine + a deterministic **mock adapter** (an in-process
   fake game implementing the protocol) covering full run pipelines, CLI exit codes
   and API behaviour.
3. **Real-game (e2e) tests** — the actual Godot builds of Echoes of Outpost 7 v1.0/1.1/1.2
   driven through the reference adapter: baseline passes contracts, v1.1 regressions are
   detected, v1.2 fixes pass, fixtures stay immutable, save/reload behaviour verified.
4. **Defect injection** — deliberate temporary defects in engine code and game code
   verify that the test suite detects them (documented procedure, run in CI nightly
   and before release).

Browser acceptance tests use Playwright (optional extra; documented download cost).

## Consequences

- Positive: claims are backed by executable evidence at every layer.
- Negative: e2e tests require the Godot binary and materialised builds; they are
  skipped (visible, not silent) when unavailable, and CI installs Godot for them.
- Test counts are secondary to meaningful coverage; each acceptance criterion maps to
  at least one test.