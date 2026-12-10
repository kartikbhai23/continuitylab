# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/), and the project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Project foundations: charter, architecture, ADRs 0001–0006, security model,
  roadmap, contribution and agent workflow documents.
- Python package skeleton with strict dependency set (FastAPI, pydantic v2, click,
  rich, httpx) and reproducible uv-based installation.
- MIT license.
- Engine-independent compatibility engine: scenarios, immutable hashed save fixtures
  (Save Museum), canonical observations, behavioural comparison, first-divergence
  attribution, structured Markdown/HTML/JSON reports and reproduction bundles.
- Versioned adapter protocol (`cl_protocol: 1`) over stdio with a supervised subprocess
  client (bounded startup, per-request timeouts, crash/oversize/malformed handling) and
  a reference Godot 4 adapter.
- Declarative behavioural contracts (closed evaluator, no arbitrary code execution) with
  explicit, auditable waivers; bounded deterministic scenario exploration with honest
  completeness reporting; ddmin-style regression minimisation with fresh-run validation.
- CLI (`continuitylab`) with stable exit codes: init, version, fixture, validate, run,
  explore, gate, report, bundle, serve, hello, demo.
- Local web dashboard (React + TS + Vite): overview, runs, regression inspector, state
  diff, Save Museum, scenarios, contract editor, live exploration, versions, settings;
  served by `continuitylab serve`.
- Demonstration game **Echoes of Outpost 7** (Godot 4) with three version snapshots and
  a `cl_protocol:1` reference adapter; real-game end-to-end tests.
- Self-contained `continuitylab demo` command (mock adapter) for one-command onboarding.
- CI (`.github/workflows/ci.yml`) and compatibility release gate
  (`.github/workflows/release-gate.yml`); `docs/RELEASE_PROCESS.md`.
- Process-adapter robustness tests (malformed/oversized/crash/timeout/error envelopes).

### Changed
- Nothing yet — pre-release.

### Deprecated / Removed / Fixed / Security
- Nothing yet — pre-release.