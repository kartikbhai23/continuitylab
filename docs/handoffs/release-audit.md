# Handoff — release audit and correction (agent: lead)

## Current objective

Independent release audit of ContinuityLab (ten required reviews), then correction
of confirmed release-blocking defects within approved scope, re-verification, and
an independent specialist review of the corrections. Audit record: `RELEASE_AUDIT.md`
(repo root). This handoff covers the audit + correction span.

## Completed work

1. **Audit (pre-fix, written before any code change):** `RELEASE_AUDIT.md` —
   requirements traceability vs `PROJECT_CHARTER.md`, algorithm correctness with
   adversarial tests, security review, launched Godot demo game with rendered
   screenshots, dashboard browser journeys, packaged-release install in fresh
   isolated environments, test-quality review with defect injection, prior-art
   differentiation, release quality, continuity from repo docs. Findings register
   F-1..F-32 with severity and verified/unsupported/untested classification.
   Six release blockers: F-1 (wheel lost dashboard), F-2 (false-pass verdicts),
   F-3 (bool/int equality), F-12 (private paths in sdist), F-23 (contract-ref
   escape), F-24 (DNS-rebinding chain).
2. **Corrections applied** (narrow, architecture preserved): see `RELEASE_AUDIT.md`
   §12.1 evidence table for per-finding verification. Highlights: dashboard
   bundled into wheel+sdist with deterministic sdist include list; type-aware
   equality; root/last-clean contract evaluation; `resolve_contract_ref`
   containment; `TrustedHostMiddleware`; bounded stdin write and job shutdown;
   4 MiB body cap; `websockets` dependency; contract click-load endpoint;
   mutation-checked regression tests for explorer pair dedup and message size cap.
3. **Documentation:** ARCHITECTURE §5.1/§5.3 (drift design decision), §11 (real
   CLI surface), §15 (16 documented algorithmic limitations); SECURITY §4.5–4.7
   (local-trust boundaries); DEVELOPMENT_STATUS header; .gitignore repairs;
   CI matrix + 3.14; `uv.lock` generated.
4. **Re-verification:** full suite 137 passed (Godot e2e enabled via
   `CONTINUITYLAB_GODOT_BIN`); adversarial algo suite 143 passed / 6 failed —
   exactly the documented defect-documenting set; gate block (exit 1) and gate
   pass (exit 0) re-run with real Godot; fresh wheel and sdist installs serve the
   dashboard; browser journey verified contract template validity and click-load.

## Modified files

- `src/continuitylab/contracts/schema.py`, `contracts/evaluation.py`,
  `contracts/predicates.py`, `contracts/canonical.py`
- `src/continuitylab/core/session.py`, `core/explorer`→`exploration/explorer.py`,
  `minimisation/minimiser.py`
- `src/continuitylab/api/app.py`, `api/routes.py`, `api/jobs.py`
- `src/continuitylab/adapters/process.py`
- `src/continuitylab/cli/main.py`
- `dashboard/src/api.ts`, `dashboard/src/views/Contracts.tsx`, `dashboard/dist/*` (rebuilt)
- `pyproject.toml`, `.gitignore`, `.github/workflows/ci.yml`, `uv.lock`
- `tests/integration/test_exploration.py`, `tests/integration/test_process_adapter.py`,
  `tests/integration/test_api.py`, `tests/e2e/test_dashboard.py`,
  `tests/e2e/test_godot_adapter.py`, `scripts/capture_fixtures.py`
- `ARCHITECTURE.md`, `SECURITY.md`, `DEVELOPMENT_STATUS.md`,
  `docs/handoffs/lead.md`, `docs/handoffs/godot-game.md`, `RELEASE_AUDIT.md`

## Technical decisions

- Dashboard resolution order in `create_app`: explicit argument → bundled
  `continuitylab/dashboard/dist` → repo `dashboard/dist` (source checkout).
- sdist uses an explicit include list plus excludes; hatchling's default
  selection was unreliable (inode-dedup walk shadowed by scratch symlinks).
- Save/reload drift stays informational (design decision, documented).
- Local-trust boundaries (import paths, path disclosure in errors) documented in
  SECURITY §4 rather than restricted, per local-first threat model.

## Test results (commands)

- `CONTINUITYLAB_GODOT_BIN=<godot> LIBGL_ALWAYS_SOFTWARE=1 .venv/bin/python -m pytest -q`
  → 139 passed (includes F-26/F-27 regression tests added after review).
- `.venv/bin/python -m pytest .audit-scratch/algo -q` → 143 passed, 6 failed
  (by-design defect-documenting assertions).
- `continuitylab gate --project .audit-scratch/lead/gate-proj` → exit 1 (block);
  `--project .audit-scratch/lead/gate-proj-pass` → exit 0 (pass).
- Fresh-venv installs from `dist/continuitylab-0.1.0-py3-none-any.whl` and
  `dist/continuitylab-0.1.0.tar.gz`: `GET /` serves dashboard HTML + assets.
- WS probe: `/api/ws` streams job events during a live run job.

## Unresolved issues

- Independent specialist review completed: APPROVE WITH COMMENTS; all seven
  comments (N-1..N-7) resolved and recorded in `RELEASE_AUDIT.md` §12.2. Final
  verdict in §13: READY for release (local distribution).
- Documented limitations in ARCHITECTURE §15 remain open by decision, not defect.

## Exact next steps

1. Read `RELEASE_AUDIT.md` §12.1 and §13; confirm verdict wording matches the
   latest evidence.
2. Fold specialist review findings into the register and verdict if any.
3. Commit at verified milestones locally only; no publication without owner
   approval (AGENTS.md §9).

## Verified vs unfinished

- **Verified:** all items under Test results above; blocker corrections F-1..F-3,
  F-12, F-23, F-24 and medium corrections F-4..F-8, F-10, F-11, F-18.
- **Unfinished:** none. Final verdict: READY for release (local distribution;
  no publication without owner approval).