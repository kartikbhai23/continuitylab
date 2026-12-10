# Handoff record: fix-reviewer (release-audit correction review)

**Owner:** fix-reviewer
**Updated:** 2026-12-10T18:59+05:30
**Status:** complete

## Current objective

Independent specialist review of ContinuityLab correction commit `362591c` (parent `ea2522c`),
which corrects the `RELEASE_AUDIT.md` findings F-1..F-32. Judge whether each correction is
correct, narrow, and regression-free; whether new/changed tests pin the fixed behaviour; and
deliver a verdict (approve / approve-with-comments / reject) with evidence. Full per-finding
verdicts live in `.audit-scratch/review/FINDINGS.md`.

## Completed work

- [x] Read `RELEASE_AUDIT.md` §11 register, §12 correction plan, §12.1 evidence table — evidence: `RELEASE_AUDIT.md:105-182,362-410`
- [x] Reviewed all six blocker fixes (F-1, F-2, F-3, F-12, F-23, F-24) in the commit diff — evidence: `git show 362591c`, per-finding verdicts in `.audit-scratch/review/FINDINGS.md`
- [x] Reviewed medium/low corrections (F-4..F-8, F-10, F-11, F-18, F-26/27, F-29, F-31, F-32) — evidence: same
- [x] Mutation-verified the two new F-10 regression tests on a source copy — evidence: `.audit-scratch/review/mutant/` (dedup disabled → dedup test fails with 15 states vs 4; size cap disabled → oversized test fails; unmutated copy passes)
- [x] Reran full suite — evidence: `.audit-scratch/review/full-suite.log` (137 passed, exit 0)
- [x] Reran adversarial suite — evidence: `.audit-scratch/review/algo-suite.log` (143 passed / 6 failed, all six explained by fixes)
- [x] Independent dynamic probes — evidence: `.audit-scratch/review/probe_blockers.py` (7 passed), `probe_security.py` (18 passed), `probe_io_bounds.py` (3 passed)
- [x] Gate exit codes verified with real Godot — evidence: `.audit-scratch/review/gate-block.log` (exit 1), `gate-pass.log` (exit 0)
- [x] Fresh packaging verification — evidence: `uv build` from committed tree into `.audit-scratch/review/dist/`; fresh wheel contains all fixes + bundled dashboard; fresh-venv install serves dashboard (200) and rejects evil Host (400)
- [x] Doc consistency pass (ARCHITECTURE §11/§15, SECURITY §4, DEVELOPMENT_STATUS, handoffs, RELEASE_PROCESS) — evidence: FINDINGS.md "Doc consistency" section

## Modified files

- `.audit-scratch/review/FINDINGS.md` — this review's full per-finding verdicts and evidence (scratch deliverable)
- `.audit-scratch/review/probe_blockers.py`, `probe_security.py`, `probe_io_bounds.py` — independent probe suites (scratch)
- `.audit-scratch/review/mutant/` — mutated source copy for F-10 mutation experiments (scratch; working tree never modified)
- `.audit-scratch/review/dist/`, `fresh-wheel/`, `fresh-sdist/`, `fresh-venv/`, `uv-cache/` — fresh-build packaging verification artifacts (scratch)
- `.audit-scratch/review/full-suite.log`, `algo-suite.log`, `gate-block.log`, `gate-pass.log` — test/gate evidence logs (scratch)
- `docs/handoffs/release-audit-review.md` — this handoff record
- **No source, test, or documentation files outside `.audit-scratch/review/` and this handoff were modified. No commits made.**

## Technical decisions

- Reviewed the **committed** tree (`362591c`), not the working tree (which carries an uncommitted cosmetic `RELEASE_AUDIT.md` whitespace change — noted as N-7).
- Mutation experiments run on a **copy** (`PYTHONPATH`-activated, asserted to shadow the editable install) so the working tree is never mutated.
- Fresh artifacts built with `uv build --out-dir .audit-scratch/review/dist` and a workspace-local `UV_CACHE_DIR` (the default uv cache is on a read-only filesystem); the repo's `dist/` was left untouched.
- Fresh-venv verification installed the **fresh** wheel (not the stale `dist/` one) to validate the final committed state end-to-end.

## Test results

```
CONTINUITYLAB_GODOT_BIN=<private-home>/AI/tools/godot-4.7.2/godot LIBGL_ALWAYS_SOFTWARE=1 \
  .venv/bin/python -m pytest -q -p no:cacheprovider
→ 137 passed, 1 warning, exit 0

.venv/bin/python -m pytest .audit-scratch/algo -q -p no:cacheprovider
→ 143 passed, 6 failed (by design; all six explained by the fixes — see FINDINGS.md)

.venv/bin/python -m pytest .audit-scratch/review/probe_blockers.py -q   → 7 passed
.venv/bin/python -m pytest .audit-scratch/review/probe_security.py -q   → 18 passed
.venv/bin/python -m pytest .audit-scratch/review/probe_io_bounds.py -q  → 3 passed

# F-10 mutation experiments (mutant copy):
dedup disabled  → test_state_pair_dedup_evaluates_each_pair_once FAILED (15 states vs 4)
size cap disabled → test_oversized_message_closes_connection FAILED (no "oversized" event)
unmutated copy  → both PASSED

# Gate (real Godot):
continuitylab gate --project .audit-scratch/lead/gate-proj       → exit 1 (FAILED, regression detected)
continuitylab gate --project .audit-scratch/lead/gate-proj-pass  → exit 0 (PASSED)

# Fresh packaging (uv build from committed tree):
fresh wheel: _RequestBodyLimit + TrustedHostMiddleware + Query clamps + websockets dep + bundled dashboard
fresh sdist: no scratch/venv leakage; 1 residual <private-home> (RELEASE_AUDIT.md:438 — N-2)
fresh-venv install of fresh wheel: GET / → 200 text/html; asset → 200; evil Host → 400; local Host → 200
```

## Unresolved issues

- **N-1 (MEDIUM, release process):** `dist/` artifacts are stale relative to `362591c` — the wheel lacks F-29/F-31/F-32 fixes and the `websockets` dependency; the sdist ships the pre-fix audit register. Impact: releasing the current `dist/` would ship a wheel missing three medium/low fixes (and `/api/ws` would 404 again without `websockets`). **Must rebuild `dist/` from the committed tree before release** (a correct fresh build is already verified in `.audit-scratch/review/dist/`).
- **N-2 (LOW):** fresh sdist contains 1 `<private-home>` occurrence — `RELEASE_AUDIT.md:438` (the F-12 evidence line itself). Impact: charter criterion 13 not strictly met; audit's "0 occurrences" claim false for a rebuild. Fix: rewrite the line to `<private-home>` (the doc's own convention) or exclude the audit doc from the sdist.
- **N-3 (LOW):** SECURITY.md lacks the required Host-validation / residual-boundary documentation (§12 item 6); `cli/main.py` comment cites wrong section (§2.2). Impact: documentation gap only; behaviour verified.
- **N-4 (LOW):** evidence-accuracy nits in RELEASE_AUDIT.md (F-2 "zero contract results" wording; F-6 "defect assertion" wording; stale symmetric-failure test docstring). Impact: none functional.
- **N-5 (LOW):** no repo regression tests for F-26/F-27 (behaviour verified by probes only). Impact: future regressions in stdin-write timeout / bounded shutdown would not be caught by the suite.
- **N-6 (LOW):** `docs/RELEASE_PROCESS.md:25` CI-matrix description stale (3.11–3.13 vs actual 3.11–3.14).

## Exact next steps

1. **Rebuild release artifacts** from `362591c` (or later): `uv build` (or `python -m build`) so `dist/` contains the F-29/F-31/F-32 fixes and the `websockets` dependency; re-verify a fresh-venv install serves the dashboard. (A verified-correct build already exists in `.audit-scratch/review/dist/`.)
2. Close N-2: rewrite `RELEASE_AUDIT.md:438` to use `<private-home>` instead of the literal `<private-home>`, then rebuild the sdist and re-scan (expect 0 occurrences).
3. Close N-3: add a SECURITY.md note on Host-header validation (TrustedHostMiddleware, loopback allow-list, CLI `serve --host` behaviour) and fix the `cli/main.py` section reference.
4. Optionally close N-4/N-6 (evidence wording; RELEASE_PROCESS CI-matrix line) and N-5 (add F-26/F-27 regression tests; probe patterns in `.audit-scratch/review/probe_io_bounds.py` are reusable).
5. Update the two stale adversarial set-path tests to pass `set_paths` via their `ctx()` helper so they exercise the F-6 fix instead of failing on a stale assertion.

## Verified vs unfinished

**Verified:**
- All six blocker fixes correct and pinned: F-1 (fresh wheel + fresh-venv dashboard 200), F-2 (root/last-clean evaluation; adversarial defect tests flipped), F-3 (strict_equal probes), F-12 (source sanitised; residual N-2), F-23 (6 escape probes → 400, no content echo; legit ref 200), F-24 (6 Host probes incl. port-bearing Host; evil 400 / local 200).
- Medium/low fixes correct: F-4, F-5, F-6, F-7, F-8, F-10 (mutation-verified), F-11 (endpoint + bundle), F-18 (e2e ran and passed), F-26 (0.50s bounded timeout + kill), F-27 (0.50s bounded shutdown; quick job completes), F-29 (413 on 5 MiB + 6 MiB streamed), F-31 (422 clamps), F-32 (websockets in lock + fresh wheel METADATA + installed).
- No regressions: full suite 137 passed; adversarial 143/6 with all six explained; gate exit codes 1/0; dashboard dist in sync; API changes additive or intentional.

**Unfinished (not part of this review's scope):**
- The N-1..N-6 follow-ups above (all owned by lead/docs-release; this review made no source/doc edits).
- Browser-level re-drive of the F-11 contract-editor journey (endpoint + bundle verified; lead's screenshot evidence accepted).