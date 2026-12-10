# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/), and the project
adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.1-alpha] - 2026-12-10

### Added
- CI `artifacts` job: installs the built wheel and sdist into clean virtual
  environments and runs the test suite against the installed distributions.
- `Release Candidate` workflow (on `v*` tags and manual dispatch): mandatory
  real Godot 4.7.2 e2e and pinned Playwright 1.65.3 browser e2e — a skipped
  mandatory check fails the workflow — plus verification of both release-gate
  outcomes (regressed blocks, corrected passes).
- `scripts/verify_gate_outcomes.sh` and `scripts/make_sha256sums.sh`
  (generates `dist/SHA256SUMS.txt` for release downloads).
- `docs/TUTORIAL_GODOT_INTEGRATION.md`: practical walkthrough for external
  Godot developers integrating ContinuityLab into an existing game.
- README: CI / Release Gate / license badges, prominent v0.1.1-alpha download
  links, platform support matrix (Linux tested; macOS and Windows untested) and
  a "See it in action" media section.
- `docs/COMMUNITY_LAUNCH.md`: owner-gated community outreach plan; community
  feedback channel #5 (maintainer-created tasks #1–#4 are tracked internally
  per ROADMAP.md; see `docs/ISSUE_RESOLUTION_0.1.1.md`).

### Changed
- README quick start: virtual-environment activation for Linux/macOS/Windows
  and direct installation from GitHub release assets.
- `docs/RELEASE_PROCESS.md`: version consistency checklist, explicit no-PyPI
  policy, and a release-cut procedure including clean-environment verification
  and SHA256SUMS.
- Maintenance policy: internal development tasks are tracked in ROADMAP.md and
  DEVELOPMENT_STATUS.md and executed by maintainer agents; recruitment labels
  removed from maintainer-created issues #1–#4 (kept open as suggestion
  records); issue reconciliation reported in `docs/ISSUE_RESOLUTION_0.1.1.md`.

### Fixed
- Fresh-clone installation: `dashboard/dist` is now a committed build artifact
  with a CI freshness guard, fixing the hatchling "Forced include not found"
  failure that broke every fresh-clone install (CI jobs, release gate and
  contributor onboarding).
- Documentation that assumed PyPI publication now uses GitHub release asset
  URLs.

## [0.1.0-alpha] - 2026-12-10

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