# RELEASE_AUDIT.md — Independent release audit of ContinuityLab 0.1.0

**Auditor:** independent principal software quality architect / release auditor (lead session)
**Date:** 2026-12-10
**Scope:** the entire repository at commit `ea2522c` (working tree clean at audit start), plus
independently executed evidence: test-suite reruns, adversarial test suites, defect-injection
campaigns, real Godot gameplay sessions, rendered UI screenshots, browser-automation journeys,
fresh-environment package installs, CLI/gate exit-code verification, and artifact inspection.

**Method and evidence conventions.**
- Every claim below links to executable evidence produced *during this audit* (commands, test
  files, screenshots, exit codes). Author-reported successes were treated as claims, not evidence.
- Repository sources were treated as READ-ONLY during the audit phase. All audit scratch work
  lives in `.audit-scratch/` (untracked; removed or retained per owner decision after fixes).
- Three independent specialist subagents were commissioned (algorithms, security, dashboard)
  under the project's specialist-production policy (AGENTS.md rules 2–6): bounded briefs,
  acceptance criteria, handoff records, no repository writes. Their deliverables are under
  `.audit-scratch/{algo,sec,dash}/` and are cited as specialist evidence; their key claims were
  independently reproduced by the lead where feasible.
- "Verified pass" = independently executed evidence. "Failure" = executed evidence contradicting
  a claim. "Unsupported" = claimed but no executable evidence found. "Untested" = no evidence
  either way (disclosed, not assumed).

---

## Executive summary

ContinuityLab is a genuinely working product: the compatibility engine, contract evaluator,
explorer, minimiser, museum, CLI, gate, API and dashboard all execute and produce correct,
honest results on the paths exercised in this audit, including against three real Godot game
builds. The 136-test suite passes; 12 real-Godot e2e tests pass; the demo game's two deliberate
v1.1 regressions and the v1.2 corrections were verified by execution and by rendered UI
screenshots; the gate blocks regressed candidates and passes corrected ones with correct exit
codes.

However, the audit confirms **release-blocking defects** that must be corrected before a
release claim is defensible:

1. **Packaged releases lose the dashboard** (wheel/sdist contain no built dashboard and the
   server's fallback path only resolves inside a source checkout). A studio following the
   documented `pip install continuitylab` procedure gets an API-only server. Charter criteria 1
   and 9 fail on the release path.
2. **False `pass` verdicts in two edge cases** (empty scenario; final step failing symmetrically
   on both sides): contracts are never evaluated and the run is reported `pass` with zero
   contract results. This violates the product's core honesty invariant.
3. **Bool/int confusion in the contract evaluator** (`True == 1` in Python): a `value_compare`
   rule expecting `true` passes when the game returns `1`, masking regressions; `ne:false`
   falsely violates on `0`.
4. **Release artifacts contain private paths** (sdist embeds `<private-home>/...` in handoff records,
   a test default and a script), violating charter criterion 13.
5. **Scenario contract references escape project containment** and the validation error echoes
   file contents (security V1), contradicting SECURITY.md §2.1.
6. **DNS-rebinding RCE chain**: the localhost API accepts any Host header, is unauthenticated,
   and `POST /api/versions` + a run execute arbitrary commands (security V2), contradicting
   SECURITY.md §2.2/§4.4.

Additional medium/low findings (waiver date handling, set-path canonicalisation in contract
evaluation, numeric_delta crash, explorer/minimiser edge semantics, two test-coverage gaps,
dashboard contract-editor defects, documentation drift) are registered below with dispositions.

**Verdict: NOT READY for release as-is.** The product is close to releasable; the six
release-blocking defects above are narrow, well-understood and fixable without architectural
change. A corrected release must pass the re-verification plan in §12 and an independent
specialist review of the corrections.

---

## 1. Requirements traceability

Sources of requirements: `PROJECT_CHARTER.md` (§3 goals, §4 deliverables, §7 acceptance
criteria), `ARCHITECTURE.md`, `docs/ADAPTER_PROTOCOL.md`, `docs/BEHAVIOUR_CONTRACTS.md`.

### 1.1 Charter goals / deliverables

| Requirement | Status | Evidence |
|---|---|---|
| Detect behavioural save regressions across game versions | Verified pass | Gate blocks v1.1 candidate (exit 1) and passes v1.2 (exit 0) against real Godot builds: `.audit-scratch/lead/gate-proj` runs; e2e `test_compatibility_v11_is_regression` / `test_compatibility_v12_passes`; lead driver `.audit-scratch/lead/play_versions.py` (28/28 checks) |
| Engine-independent adapter protocol (`cl_protocol:1`) | Verified pass | Protocol conformance e2e ×3 versions; lead driver exercised hello/observe/execute/migrate/load/save/terminate raw |
| Immutable hash-verified Save Museum | Verified pass | `fixture import` write-once + sha256 verify (lead run); manifest hashes verified 4/4 (`.audit-scratch` check); museum unit tests |
| Declarative behavioural contracts with waivers, closed evaluator | Verified pass (with defects F-3..F-6) | Contract e2e + unit tests; adversarial suite `.audit-scratch/algo/` exposes evaluator defects |
| Bounded deterministic exploration with honest outcomes | Verified pass (caveats F-7/F-8) | Explorer unit tests; dashboard explore journey shows `partial_limit` honestly (`.audit-scratch/dash/`); algo robustness tests |
| ddmin-style minimisation with fresh-run validation | Verified pass (caveat F-8) | Minimiser unit tests; demo output shows honest "locally minimised" label |
| CLI with stable exit codes | Verified pass | Lead-verified: 0 (gate pass), 1 (gate block / demo detection), 2 (config error), plus `--version`/`--help` from wheel install |
| Local web dashboard | Partial (F-1) | Repo install: 13/15 browser journeys pass (`.audit-scratch/dash/`); wheel install: dashboard not served (lead curl evidence) |
| Demo game with 3 versions + reference adapter | Verified pass | Lead driver + rendered UI screenshots (`.audit-scratch/lead/shots/`); 12 Godot e2e tests |
| Reports + reproduction bundles | Verified pass | Demo emits md/html/json; `bundle export` + `bundle inspect` round-trip (lead run) |
| CI + compatibility release gate workflows | Partial (untested here) | Workflows exist and are coherent (`.github/workflows/`); **not executed** — GitHub Actions cannot run without publication; CI matrix omits the dev Python 3.14 (F-17) |

### 1.2 Charter §7 acceptance criteria (release gate)

| # | Criterion | Verdict | Evidence / gap |
|---|---|---|---|
| 1 | Installs from documented instructions | **Partial** | Fresh venv + wheel install works for CLI/demo/gate (lead); README editable-install path works (repo venv). But packaged install silently loses the dashboard (F-1) |
| 2 | Demo runnable without credentials | Verified pass | `continuitylab demo` from wheel install: regression detected, reports written, exit 1 by design (lead) |
| 3 | Stable baseline passes its contracts | Verified pass | Gate pass path on v1.2 candidate (exit 0, lead); e2e v1.2 pass; driver: v1.0 sequence satisfies abilities contract |
| 4 | Known candidate regressions detected | Verified pass | Gate blocks v1.1 (exit 1); demo detects mock regression; e2e regression verdict; driver: scan lost + flags erased in v1.1 |
| 5 | Evidence reproducible from exported scenario | Verified pass | `bundle export` → `bundle inspect` (metadata, reproducibility hash) (lead); demo report + minimised reproduction with fresh-run validation |
| 6 | Corrected versions pass previously failing contracts | Verified pass | v1.2 gate pass (exit 0); e2e v1.2 pass; driver: scan unlocked + flags preserved |
| 7 | Bounded/inconclusive exploration reported accurately | Verified pass (caveats) | Dashboard explore journey: `partial_limit`, 200 states, 51 violations == API (`.audit-scratch/dash/`); algo suite verified determinism/limits/timeout honesty; caveats F-7/F-8 |
| 8 | Historical saves unchanged after any run | Verified pass | Driver: fixture sha256 identical before/after all runs; museum write-once tests |
| 9 | Dashboard displays genuine engine results | **Fail on release path / pass on repo path** | Repo install: UI↔API cross-checks pass (`.audit-scratch/dash/`); wheel install: `/` returns API-only JSON fallback (lead curl) — F-1 |
| 10 | CLI and automated release gate function correctly | Verified pass | Exit codes 0/1/2 verified against real Godot builds (lead); gate schema rejects invalid `allowed_verdicts` |
| 11 | Automated tests and real-game tests pass | Verified pass (quality caveats) | 136 passed in 18.31s (lead rerun, exit 0) incl. 12 Godot e2e; but coverage gaps F-10 and false-positive e2e assertion F-18 |
| 12 | Security limitations explicitly documented | Verified pass (caveat) | `SECURITY.md` threat model + 5 limitations; but overclaims "pinned dependency resolution (uv lock)" with no lockfile present (F-13) |
| 13 | Release artifacts contain no private paths/credentials/user data | **Fail** | sdist embeds `<private-home>/...` in 5 places (handoffs ×2, e2e test default, capture script); wheel clean (lead grep) — F-12 |
| 14 | Ready for independent developer review | **This audit** | Verdict: not ready until blockers fixed; re-review required after corrections (§12) |

---

## 2. Algorithm correctness (independent adversarial review)

Specialist evidence: `.audit-scratch/algo/FINDINGS.md` + 149 adversarial tests
(`12 failed, 137 passed` — reproduced by the lead; the 12 failures are tests asserting
*intended* behaviour, i.e. defect evidence). Lead's own gameplay verification:
`.audit-scratch/lead/play_versions.py` (28/28 checks pass).

### 2.1 Verified correct (independently exercised)

- Canonicalisation: type separation, `-0.0`, NaN/Inf rejection, idempotency, unicode key
  determinism, set-path sorting (algo suite; lead driver stable state hashes).
- Comparison/first-divergence: contract-fired, execution-error and state-hash divergence
  branches; identical both-side failures correctly treated as non-divergence.
- Exploration: pair-based BFS dedup proven necessary by scripted state machine (6 vs 3 states);
  same-seed determinism (full result equality); exact limit/timeout boundaries with honest
  outcomes; `non_reproducible` detection; replay fidelity (explorer hashes == incremental hashes).
- Minimisation: failure preservation, invalid≠pass, honest local-minimality labelling.
- Verdict classes: all five exercised; one-sided execution error → `inconclusive`; adapter-error
  containment.
- Real-game semantics (lead driver): v1.0/v1.2 unlock `scan` after `restore_power`; v1.1 does
  not (regression #1 real in code, marker `REGRESSION(v1.1)` in `game_state.gd`); v1.1
  migration drops `npc.dialogue.ren.flags` (regression #2), v1.2 preserves it (fix); save/load
  round-trips show no drift in any version; game-level failures return `ok:false` cleanly;
  unknown actions rejected; fixture sha256 immutable.

### 2.2 Defects found (severity per specialist report, lead-reproduced)

| ID | Sev | Defect | Anchor |
|---|---|---|---|
| F-2a | HIGH | Empty scenario (`actions=[]`) skips all contract evaluation → verdict `pass` even when root state violates a contract; also makes explorer-found root violations "not reproducible" | `core/session.py:252-256,273-277` |
| F-2b | HIGH | Final step failing symmetrically on both sides → contracts skipped → `pass` with zero contract results; final observations `{}` with no fallback to last clean state | `core/session.py:252-253,273-277` |
| F-3 | HIGH | Bool/int confusion via Python `==`: `eq:true` passes on `1`; `ne:false` falsely violates on `0`; pattern literal `true` matches `1` | **Fixed + verified** (type-aware equality; bool != int != str) |
| F-4 | MED | `numeric_delta` skeleton check raises `IndexError` on schema-valid wildcard rules instead of a clean verdict | **Fixed + verified** (skeleton-length guard; no crash on valid-looking rules) |
| F-5 | MED | Waiver `expires` compared as raw strings; malformed dates never expire; schema doesn't validate ISO dates | **Fixed + verified** (ISO-date waiver expiry parsing) |
| F-6 | MED | Contract evaluation canonicalises **without** `set_paths` → order-permuted set lists yield false `violated` | **Fixed + verified** (declared set_paths honoured in evaluation) |
| F-7 | MED | Explorer treats *any* both-sides failure as a consistent dead end without comparing error strings; divergent failure modes invisible, outcome stays `complete` | **Fixed + verified** (dead end only on identical errors) |
| F-8 | MED | Minimiser INVALID detection over-broad: a genuinely reproducing sequence reported `reproduced=False` | **Fixed + verified** (FAIL before INVALID; reproducing sequences reported) |
| F-9 | MED | Save/reload drift recorded in `reproducibility` but can never affect the verdict; ARCHITECTURE §5.1 step 7 claim unimplemented | **Documented** (design decision: drift informational; ARCHITECTURE §5.1/§5.3) |
| F-20 | LOW | 8 low-severity canonicalisation/explorer/verdict edge issues (mixed-type key collisions, `1e15` float boundary, unhandled `RecursionError`, dead `_canonical_value`, warning-severity drops, vacuous completeness on empty catalog, dead `error` verdict path, `exclude_skeletons` ineffective for lists) | **Documented** (ARCHITECTURE §15 known algorithmic limitations) |
| F-21 | NOTE | 8 documentation/semantics mismatches (single-element pattern lists, `value: null` literals, `numeric_delta` candidate extras, `set_compare` duplicate collapse, transient violation → pass, dead-end prefix pruning, duplicate waiver ids, bare `$` capture) | **Documented** (ARCHITECTURE §15 known algorithmic limitations) |

---

## 3. Security (independent adversarial review)

Specialist evidence: `.audit-scratch/sec/FINDINGS.md` + `.audit-scratch/sec/HANDOFF.md`
(security subagent; probes under `.audit-scratch/sec/`). Lead's own checks: fresh-environment
wheel install, artifact grep for private data, gate/CLI exit codes, bind-address inspection.

*(Security specialist findings integrated below when the subagent completes; lead-executed
checks are listed first.)*

### 3.1 Lead-executed security-relevant checks

- **Bind address:** `serve` binds 127.0.0.1 by default (lead curl to 127.0.0.1 succeeded; no
  external interface tested — localhost-only assumption documented in SECURITY.md).
- **No code execution from data:** contract evaluator is closed (no eval/exec/subprocess sinks
  observed in `contracts/`); specialist confirmation pending.
- **Private data in artifacts:** sdist contains 5 `<private-home>/...` occurrences (F-12); wheel clean.
- **Subprocess supervision:** malformed/oversized/crash/timeout/error envelopes covered by
  integration tests; but the oversized-message cap is not pinned by any test (F-10b, §7).
- **Fixture immutability:** write-once + sha256 verify exercised (lead + e2e).

### 3.2 Specialist findings (security subagent; probes in `.audit-scratch/sec/probes/`)

| ID | Sev | Finding | Anchor / evidence |
|---|---|---|---|
| F-23 (V1) | HIGH | Scenario `contracts:[...]` refs escape project containment (absolute paths and `..` honored; no `resolve_inside`); untrusted scenario data → arbitrary JSON file read; the 400 detail echoes file contents (pydantic `input_value`). Contradicts SECURITY.md §2.1 | **Fixed + verified** (resolve_contract_ref rejects all escape forms) |
| F-24 (V2) | HIGH | Unauthenticated localhost API + no `TrustedHostMiddleware` + `POST /api/versions` accepts arbitrary `command` and a run executes it → DNS-rebinding RCE chain (any Host accepted; marker file created via API-registered version). Gaps SECURITY.md §2.2/§4.4 | **Fixed + verified** (TrustedHostMiddleware; evil Host 400, local 200) |
| F-25 (V3) | MED | `POST /api/fixtures/import` accepts arbitrary filesystem paths (`/etc/passwd` imported, 201) → museum pollution + sha256 oracle; no content exfil via API | **Documented** (SECURITY §4.6: trusted-user import paths, hash-oracle bound) |
| F-26 (V4) | MED | `process.py:201` `stdin.write` has no timeout: an adapter that stops reading stdin hangs the job thread indefinitely (pipe-full); two such adapters exhaust `max_workers=2`; no cancel endpoint (405). Contradicts "bounded timeouts" claim | **Fixed + verified** (bounded stdin write; AdapterTimeoutError + kill) |
| F-27 (V5) | MED | Server death orphans adapter processes; graceful SIGTERM exits ~0.3s but abandons the running job (stays "running" in memory, no run record) and orphans non-stdin-aware adapters; SIGKILL = no cleanup | **Fixed + verified** (bounded shutdown join; 0.50s vs 1.80s graceful) |
| F-28 (R1) | LOW | Unhandled exceptions → 500/reset (version_id pattern; serialization depth; 3000-deep nesting). Server survives; no client stack-trace leak | probes |
| F-29 (R2) | LOW | No request body size limit (20 MB body, 200k-element array accepted) | **Fixed + verified** (4 MiB body cap; 413 on Content-Length and streamed) |
| F-30 (R3) | LOW | DB-forged absolute fixture `file_path` + correct sha256 → arbitrary read (matches documented limitation #5; containment gap real) | **Documented** (SECURITY §4.5 extension: data directory is trusted state) |
| F-31 (R4) | LOW | Info disclosure: absolute paths in 422 detail + `/api/diagnostics`; `/api/runs?limit=-1` returns all runs | **Fixed + documented** (runs/jobs limit clamped; SECURITY §4.7 path disclosure) |
| F-32 (R7) | INFO | `/api/ws` dead in this install (no websockets lib → 404); would be unauthenticated if installed | **Fixed + verified** (websockets dep; /api/ws streams live job events) |

### 3.3 Refuted attack classes (verified robust by dynamic probing)

Zip-slip (absolute/`../`/symlink/FIFO members), lying-header zip total-cap bypass (zipfile
truncation + CRC defeats it), fixture-id traversal, save tamper detection, SQL injection,
eval/exec/pickle/shell sinks in the contract evaluator, path-param traversal, HTML-report XSS,
job-manager bounding, crash zombies, SIGTERM→SIGKILL escalation, malformed/binary/partial
NDJSON, session-workdir cleanup. Bind verified 127.0.0.1; CORS emits no ACAO header.

---

## 4. Godot demonstration — launched and played (lead-executed)

- **Materialisation:** `scripts/materialise_versions.sh --force` rebuilds
  `build/game-v1.0|v1.1|v1.2` from `game/history/*` + `game/`; materialised v1.2 byte-identical
  to `game/` (diff clean). Regression/fix markers verified in real code
  (`REGRESSION(v1.1)` in `services/game_state.gd:242`, `services/save_system.gd:189,206`;
  `FIX(v1.2)` in `services/save_system.gd:128,157`).
- **Headless play (adapter protocol):** `.audit-scratch/lead/play_versions.py` — 28/28 checks:
  hello identity ×3 (game_id/version/schema 1/2/3, 10 actions); historical schema-1 midgame
  fixture loaded in all three versions; v1.1 migration drops `ren.flags`, v1.2 preserves;
  7-action regression sequence executes fully in all versions; `scan` unlocked in v1.0/v1.2,
  NOT in v1.1; `scan_area` succeeds where scan exists, fails cleanly where not; `save_game`
  writes a file; reload round-trip state-equal in all versions (no save/reload drift);
  repeated `restore_power` rejected; unknown action rejected; fixture sha256 unchanged.
- **UI-mode play + rendered screenshots:** autoplay driver (scratch copy; drives the real UI
  action path `Main._do_action`) rendered via Godot movie-maker with software GL
  (`LIBGL_ALWAYS_SOFTWARE=1`): `.audit-scratch/lead/shots/v12/f00000060.png` shows
  `Abilities: override, scan` + `q_reactor: completed` after `restore_power`;
  `shots/v11/f00000060.png` shows `Abilities: override` only (regression live in UI);
  `shots/v11/f00000068.png` shows log `scan_area failed: scan ability not unlocked`.
- **Visual quality assessment:** the UI is functional, legible and consistent (status panel,
  quest log, dialogue box, 9-action grid, log line) but visually plain: programmatic Control
  nodes, monochrome theme, no art/audio assets. Acceptable for an integration-realism demo per
  charter; recorded as observation F-19, not a defect against charter criteria.
- **e2e:** 12 Godot tests pass within the 136-test suite (lead rerun).

---

## 5. Dashboard (independent browser-automation review)

Specialist evidence: `.audit-scratch/dash/FINDINGS.md`, 23 screenshots in `.audit-scratch/dash/shots/`,
`audit.py`, `console-errors.json`. Verdicts: 13/15 journeys fully PASS; 0 uncaught page errors;
1 expected 404 console log on the negative journey.

Notable results: run detail cross-checked ≥3 fields UI↔API (verdict, divergence step 3
`restore_power`/`scan`, contract rule, minimised sequence, save/reload); state diff shows the
actual divergent field (`abilities.unlocked[1]` `scan` vs `—`); explore launched from UI with
live progress, result `partial_limit`/200 states/51 violations == API; deep links and
back/forward work; empty states render on a fresh project.

Defects: **F-11a (MED)** contracts-editor built-in template uses `"severity": "error"` which is
not in the schema Literal → red wall of ~15 pydantic errors on page load; **F-11b (LOW/MED)**
clicking a registered contract does not load its stored file; **F-18 (LOW)** repo e2e assertion
`text=Valid contract` is a substring false-positive ("in**valid contract** file") — the green
e2e does not prove the editor works.

---

## 6. Installation and packaging (lead-executed, fresh isolated environments)

- Fresh venv (`python3 -m venv`) + `pip install dist/continuitylab-0.1.0-py3-none-any.whl`:
  install OK; `continuitylab --version`/`--help` OK; `demo` OK (exit 1 by design, reports
  written); `gate` exit codes OK; `bundle export/inspect` OK.
- **Defect F-1 (release-blocking):** `continuitylab serve` from the wheel install returns
  `{"dashboard": "not built (run npm run build in dashboard/)"}` — the wheel contains no
  `dashboard/dist`, and `api/app.py:61` fallback `Path(__file__).parents[3]/"dashboard"/"dist"`
  resolves only inside a source checkout. `docs/RELEASE_PROCESS.md` instructs studios to
  `pip install continuitylab`; charter criteria 1 and 9 therefore fail on the release path.
- sdist inspection: 138 files incl. `game/`, dashboard *source* (no dist), docs, handoffs;
  contains private paths (F-12). Wheel: Python package only, no private paths.
- CI workflows (`ci.yml`, `release-gate.yml`) are coherent and self-testing by design but were
  **not executed** in this audit (no publication allowed; Actions require GitHub). The
  release-gate workflow's logic was replicated locally by the lead (gate block/pass paths).

---

## 7. Test quality (lead-executed defect-injection campaign)

- Suite rerun: `.venv/bin/python -m pytest tests -q` → **136 passed in 18.31s, exit 0**
  (includes 12 real-Godot e2e; dashboard e2e skipped only where no browser/dist).
- Defect injection (lab copy of `src/`+`tests/` under `.audit-scratch/lead/defect-lab/`,
  `PYTHONPATH` shadowing the editable install; baseline 135 passed + 1 skipped):

| Injected defect | Detected? | Failing tests |
|---|---|---|
| canonical key sort reversed | Yes | 2 |
| canonical set-ordering disabled | Yes | 2 |
| comparison hash-divergence disabled | Yes | 1 (thin) |
| comparison divergence step off-by-one | Yes | 1 (thin) |
| waivers ignored | Yes | 3 |
| explorer candidate-only dedup | **NO — coverage gap F-10a** | 0 |
| minimiser invalid-accepted | Yes | 5 |
| imports traversal check disabled | Yes | 1 (thin) |
| verdict regression→pass | Yes | 12 |
| process message-size cap disabled | **NO — coverage gap F-10b** | 0 |
| save/reload check disabled | Yes | 1 (thin) |

- Gap analysis: F-10a — no test pins pair-based dedup (candidate-only dedup silently changes
  exploration semantics; the algo specialist's adversarial test proves the difference).
  F-10b — the oversized-message test's fake adapter exits after writing the huge line, so the
  crash path satisfies the assertion even with the cap disabled; the live-cap behaviour is
  unpinned.
- Thin coverage (single-test detection) for comparison divergence, imports traversal,
  save/reload: detected but with low redundancy.
- False-positive assertion: F-18 (dashboard e2e substring match).
- Verdict: the suite is meaningful and mostly load-bearing, but has two real coverage gaps and
  several single-point assertions; the algo specialist's 12 defect-evidence tests show correct
  behaviour that the suite does not pin (false-pass verdicts, bool/int, waiver dates, set-path
  canonicalisation).

---

## 8. Prior art and differentiation

`docs/PRIOR_ART.md` (322 lines) reviewed: all four named projects resolved to real repositories
with licenses verified against primary sources (SaveCompat MIT; desync-doctor MIT;
godot-demo-recorder MIT (jfmherokiller) / no license (ro-nan); Quest-n-Click MIT; FreeCiv
savecompat.c GPL-2.0); approach areas cited with verified references; §6 contribution statement
is explicitly hedged as an absence-of-evidence claim bounded by the searches performed, and
lists the closest partial combinations (KanadeK portfolio, Unity/Godot save tools, SAGE
arXiv:2512.00560, patent CN122045036A). **No global-novelty claim is made** — compliant with
the audit instruction. Residual risks honestly recorded in §7 of that doc (patent landscape not
exhaustively searched; two store/listing claims unverified). Licensing/attribution: ContinuityLab
is MIT with third-party code only as citations (no vendored GPL/MIT code observed in `src/`);
the GPL-2.0 FreeCiv file is cited, not copied. Verdict: defensible differentiation statement;
no licensing blocker found.

---

## 9. Release quality

| Item | Status | Evidence / gap |
|---|---|---|
| README quickstart accurate | Verified pass | Commands verified by execution (wheel + repo) |
| docs/RELEASE_PROCESS.md | Partial | Gate usage correct; `pip install continuitylab` path loses dashboard (F-1) |
| CI workflow | Partial | pytest matrix 3.11–3.13 omits dev 3.14 (F-17); dashboard build + package build steps coherent; not executed here |
| Release-gate workflow | Verified logic (local replica) | Lead replicated block/pass paths locally against real Godot builds |
| Packaging | **Fail** | Wheel loses dashboard (F-1); sdist private paths (F-12) |
| Dependency reproducibility | **Fail (claim)** | No `uv.lock` in repo despite SECURITY.md "pinned dependency resolution (uv lock)" and `.gitignore` comment; deps are lower-bounded only (F-13) |
| `.gitignore` | Defect | Malformed merged line `# uv lock is committed for reproducibility; keep it tracked.demo-project/` swallows the `demo-project/` ignore rule (F-14) |
| Private-data exclusion | **Fail** | sdist private paths (F-12); wheel clean |
| Changelog | Verified pass | Keep-a-Changelog format; entries match verified commits |
| Docs drift | Defects | DEVELOPMENT_STATUS header stale ("hardening + release prep remain" vs M6/M7 ✅) (F-15); ARCHITECTURE §11 CLI list names non-existent commands (`contract`, `scenario`, `compare`, `minimise`) and omits real ones (`hello`, `validate`, `bundle`) (F-16) |

---

## 10. Project continuity (fresh-session reconstruction)

- Git history: 11 coherent commits on `main`, each describing verified increments with test
  counts; working tree clean at audit start (only `.audit-scratch/` untracked).
- `DEVELOPMENT_STATUS.md`: authoritative checkpoint with per-milestone tables; **header stale**
  (F-15) and M1 row says prior-art "commit pending" though committed.
- Handoff records: `docs/handoffs/lead.md`, `godot-game.md`, `research-prior-art.md` + template.
  Role-level records for algorithms/backend/frontend/QA/security/docs-release specialists are
  **absent** (F-19b): their outcomes are folded into lead.md/DEVELOPMENT_STATUS, which is
  sufficient for reconstruction but weaker than AGENTS.md rule 2 intends.
- Reconstruction test (lead): from repo docs + git alone, the current state, verified claims and
  next steps are recoverable (lead.md + DEVELOPMENT_STATUS + ARCHITECTURE + handoffs). Gaps:
  stale header could mislead a fresh session about remaining work; missing role handoffs reduce
  per-role decision provenance.
- Verdict: continuity is adequate but should be corrected (F-15, F-19b) before handover.

---

## 11. Findings register (consolidated)

Severity scale: critical = blocks any release claim; high = core correctness/honesty defect;
medium = user-visible or correctness defect with workaround; low = hygiene/docs.

| ID | Sev | Finding | Disposition |
|---|---|---|---|
| F-1 | CRITICAL | Packaged releases lose dashboard (wheel lacks dist; fallback path repo-only) | **Fixed + verified** (wheel/sdist bundle dashboard; fresh installs serve it) |
| F-2 | HIGH | False `pass` verdicts: empty scenario; symmetric final-step failure (contracts never evaluated) | **Fixed + verified** (root + last-clean evaluation; zero-result runs cannot pass) |
| F-3 | HIGH | Bool/int confusion in contract evaluator masks regressions / creates false violations | **Fixed + verified** (type-aware equality; bool != int != str) |
| F-12 | HIGH | sdist contains private paths (`<private-home>/...` ×5) — charter criterion 13 | **Fixed + verified** (sdist leak-free; env/which defaults; handoffs sanitised) |
| F-4 | MED | `numeric_delta` skeleton IndexError on schema-valid rules | **Fixed + verified** (skeleton-length guard; no crash on valid-looking rules) |
| F-5 | MED | Waiver expiry string-compare; malformed dates never expire | **Fixed + verified** (ISO-date waiver expiry parsing) |
| F-6 | MED | Contract evaluation ignores declared set_paths → false violations | **Fixed + verified** (declared set_paths honoured in evaluation) |
| F-7 | MED | Explorer dead-end ignores error-string divergence | **Fixed + verified** (dead end only on identical errors) |
| F-8 | MED | Minimiser INVALID over-broad → false `reproduced=False` | **Fixed + verified** (FAIL before INVALID; reproducing sequences reported) |
| F-9 | MED | Save/reload drift cannot affect verdict; ARCHITECTURE overclaim | **Documented** (design decision: drift informational; ARCHITECTURE §5.1/§5.3) |
| F-10 | MED | Coverage gaps: explorer pair-dedup (a), process size cap (b) | **Fixed + verified** (mutation-checked regression tests for dedup + size cap) |
| F-11 | MED | Dashboard contract editor: invalid template (a); stored contract not loaded on click (b) | **Fixed + verified** (valid template; click-load via /api/contracts/{id}/file; browser-checked) |
| F-13 | LOW | SECURITY.md uv-lock overclaim; no lockfile | **Fixed** (uv.lock generated and committed; SECURITY.md claim true) |
| F-14 | LOW | `.gitignore` malformed line swallows `demo-project/` rule | **Fixed** (.gitignore malformed line split; demo-project/ root-anchored) |
| F-15 | LOW | DEVELOPMENT_STATUS header stale | **Fixed** (DEVELOPMENT_STATUS header refreshed) |
| F-16 | LOW | ARCHITECTURE §11 CLI list stale | **Fixed** (ARCHITECTURE §11 CLI list matches installed surface) |
| F-17 | LOW | CI matrix omits Python 3.14 (dev env) | **Fixed** (CI matrix includes 3.14) |
| F-18 | LOW | Dashboard e2e substring false-positive assertion | **Fixed + verified** (strict validate-result assertion in dashboard e2e) |
| F-19 | LOW | Role-level handoff records absent | Document/add |
| F-20 | LOW | 8 low-severity algorithm edge issues | **Documented** (ARCHITECTURE §15 known algorithmic limitations) |
| F-21 | NOTE | 8 doc/semantics mismatches | **Documented** (ARCHITECTURE §15 known algorithmic limitations) |
| F-22 | OBS | Demo game visually plain (functional UI, no art/audio) | Observation; acceptable per charter |
| F-23 | HIGH | Scenario contract refs escape project containment; 400 echoes file contents (V1) | **Fixed + verified** (resolve_contract_ref rejects all escape forms) |
| F-24 | HIGH | DNS-rebinding RCE chain: no Host validation + unauthenticated mutating API executes registered commands (V2) | **Fixed + verified** (TrustedHostMiddleware; evil Host 400, local 200) |
| F-25 | MED | Fixture import accepts arbitrary filesystem paths (V3) | **Documented** (SECURITY §4.6: trusted-user import paths, hash-oracle bound) |
| F-26 | MED | `stdin.write` unbounded → job-thread hang + worker exhaustion; no cancel (V4) | **Fixed + verified** (bounded stdin write; AdapterTimeoutError + kill) |
| F-27 | MED | Adapter orphans on server death; SIGTERM abandons running job (V5) | **Fixed + verified** (bounded shutdown join; 0.50s vs 1.80s graceful) |
| F-28 | LOW | Unhandled exceptions → 500 (R1) | Document |
| F-29 | LOW | No request body size limit (R2) | **Fixed + verified** (4 MiB body cap; 413 on Content-Length and streamed) |
| F-30 | LOW | DB-forged absolute fixture path → arbitrary read (R3) | **Documented** (SECURITY §4.5 extension: data directory is trusted state) |
| F-31 | LOW | Info disclosure in 422 detail / diagnostics / limit=-1 (R4) | **Fixed + documented** (runs/jobs limit clamped; SECURITY §4.7 path disclosure) |
| F-32 | LOW | `/api/ws` 404 without websockets lib (R7) | **Fixed + verified** (websockets dep; /api/ws streams live job events) |

---

## 12. Correction plan and re-verification (post-audit)

Release-blocking corrections (narrow, no architectural change):
1. **F-1:** bundle the built dashboard into wheel+sdist (hatch force-include) and resolve the
   bundled dist first in `create_app`; rebuild artifacts; re-test fresh wheel install + serve.
2. **F-2:** evaluate contracts against the root observation for empty scenarios and against the
   last clean observation when the final step fails symmetrically; a run with zero contract
   results must not report `pass`.
3. **F-3:** type-aware equality in the evaluator/predicates (bool ≠ int ≠ str).
4. **F-12:** sanitise private paths in sdist-included files (test default → env/`which`;
   script default; handoff path placeholders).
5. **F-23:** resolve scenario contract refs with `resolve_inside(project_dir)`; reject escapes
   without echoing file contents in error details.
6. **F-24:** add Host-header validation (`TrustedHostMiddleware` allow-listing localhost) and
   document the residual local-trust boundary in SECURITY.md.
Medium corrections: F-4, F-5, F-6, F-7, F-10 (regression tests), F-11 (template + click-load),
F-18 (assertion). Low corrections: F-13..F-17, F-19b documentation. Documented limitations:
F-8 (if not cleanly fixable), F-9, F-20, F-21.

Re-verification after corrections: full suite rerun; algo adversarial suite rerun (defect-evidence
tests for fixed findings must flip to pass; remaining failures must equal the documented
unfixed set); fresh wheel install + serve dashboard test; gate block/pass re-run; defect-injection
spot checks for F-10 gaps; independent specialist review of the correction diff.

---

### 12.1 Correction evidence (post-fix verification, 2026-12-10)

All corrections below were applied after this audit was written (§1–§11 are the
pre-fix record and are not retro-edited except the register status column).

| Finding | Correction | Verification evidence |
|---|---|---|
| F-1 | `dashboard/dist` force-included in wheel and sdist; `create_app` resolves bundled dist first (`parents[1]`), repo dist second | `uv build` wheel contains `continuitylab/dashboard/dist/*` (3 entries); fresh venv from wheel: `GET /` → 200 `text/html` + asset 200; fresh venv from sdist: same; sdist = 142 entries incl. `game/`, `examples/`, `scripts/`, bundled dist; no `.audit-scratch`/`.venv` |
| F-2 | Contracts evaluated at root observation for empty scenarios and at last clean observation on symmetric final failure; a run that declares contracts but evaluates zero of them cannot report `pass` (a scenario declaring no contracts still passes vacuously, by design) | algo suite: `test_empty_scenario_root_violation_false_pass_defect` and `test_symmetric_final_failure_false_pass_defect` now fail on their defect-documenting assertions (verdicts correct); full suite green |
| F-3 | Type-aware equality in evaluator + predicates (`strict_equal`) | probe: `true` vs `1` no longer equal under eq/ne; three expectation probes confirmed |
| F-4 | `numeric_delta` skeleton-length guard before indexing | probe: both rule shapes return violations, no crash |
| F-5 | Waiver expiry parsed as ISO date | algo waiver tests behave per documented design |
| F-6 | `EvaluationContext.set_paths` honoured in evaluation | probes confirm order-dependent verdicts respect declared set paths; the two algo set-path tests fail only because their harness never passes `set_paths` into the evaluation context (stale harness, review N-4) |
| F-7 | Dead end only when both sides fail with identical errors | explorer probes + suite |
| F-8 | FAIL-before-INVALID ordering in minimiser predicate | code + suite (reproducing sequences reported `reproduced=True`) |
| F-9 | Design decision documented: drift informational | ARCHITECTURE §5.1 step 7 + §5.3 |
| F-10 | Regression tests for pair dedup and message size cap | `test_state_pair_dedup_evaluates_each_pair_once` (fails when dedup check removed); `test_oversized_message_closes_connection` strengthened (fails when cap check removed) |
| F-11 | Template severity `regression`; stored contract click-load via new `GET /api/contracts/{id}/file` | browser journey: template validates ("✓ Valid contract"); clicking `abilities-never-lost` loads stored rule text (screenshots `.audit-scratch/lead/secfix/contracts-*.png`) |
| F-12 | Env/`which` Godot defaults; handoffs sanitised; sdist checked | sdist scan: 0 `<private-home>` occurrences (post-fix rescan) |
| F-13 | `uv lock` generated (32 packages) | `uv.lock` present; SECURITY.md supply-chain claim true |
| F-14 | `.gitignore` merged line split; `demo-project/` root-anchored; `.audit-scratch/` ignored | ignore rules verified against committed sample |
| F-15/16/17 | Status header, CLI list, CI matrix refreshed | docs/CI inspected |
| F-18 | Strict `.validate-result` assertion | dashboard e2e in full-suite run |
| F-20/21 | 16 documented limitations | ARCHITECTURE §15 |
| F-23 | `resolve_contract_ref` with symlink-escape rejection | 4 escape forms rejected (absolute, `..`, null byte, symlink) |
| F-24 | `TrustedHostMiddleware` allow-list | evil Host → 400; localhost/127.0.0.1 → 200 |
| F-25/30/31 | Documented local-trust boundaries; `limit` clamped (`ge=1`) | SECURITY §4.5–4.7; `limit=-1`/`limit=0` → 422 |
| F-26 | Bounded stdin write with kill on expiry | stall-adapter probe: `AdapterTimeoutError` after 1.0 s, process killed |
| F-27 | `JobManager.shutdown` bounded join | probe: 0.50 s bounded vs 1.80 s graceful |
| F-29 | 4 MiB request-body cap (Content-Length + streamed) | 5 MB body → 413; small body reaches handler |
| F-32 | `websockets>=12` dependency | live probe: `/api/ws` streams `job_status`, `baseline_loaded`, `candidate_migrated`, `candidate_loaded` during a run job |

Re-verification runs (post-fix): full suite **137 passed** (incl. Godot e2e with
`CONTINUITYLAB_GODOT_BIN` set); adversarial algo suite **143 passed, 6 failed** —
the 6 failures are exactly the documented defect-documenting assertions that
must fail once the defects are fixed; gate block path exit 1 (v1.1 regression
blocked), gate pass path exit 0 (v1.2 requirement passes).

### 12.2 Independent review of the corrections (2026-12-10)

An independent specialist reviewer (not the author of the corrections) reviewed
the correction diff `ea2522c..362591c`, re-ran the full and adversarial suites,
probed the blocker fixes dynamically (7 + 18 + 3 probes), mutation-tested the
F-10 regression tests on a source copy, and re-built the packages in a fresh
venv. Verdict: **APPROVE WITH COMMENTS**. Evidence:
`.audit-scratch/review/FINDINGS.md` and `docs/handoffs/release-audit-review.md`.

Blocker verdicts: F-1, F-2, F-3, F-23 **CONFIRMED FIXED**; F-12 and F-24
**CONFIRMED FIXED in code** with documentation residuals (N-2, N-3 below).
Medium/low corrections F-4..F-8, F-10, F-11, F-18, F-26, F-27, F-29, F-31, F-32:
all **CONFIRMED FIXED**. No regressions found in the committed source.

Review comments and dispositions:

| Comment | Severity | Disposition |
|---|---|---|
| N-1 `dist/` artifacts stale vs the correction commit | MEDIUM | **Resolved:** artifacts rebuilt after all corrections; wheel verified to carry the `websockets` dependency, body cap, limit clamps and bundled dashboard; sdist 145 entries, zero private-path leaks |
| N-2 one `<private-home>` occurrence in the audit evidence line | LOW | **Resolved:** rewritten to the `<private-home>` convention; the reviewer handoff (4 occurrences) sanitised too; sdist rebuilt and rescanned |
| N-3 SECURITY.md missing Host-validation documentation; CLI comment cited the wrong section | LOW | **Resolved:** Host-validation bullet added to SECURITY §2.3; CLI comment now cites §2.3 |
| N-4 evidence-accuracy wording (F-2 vacuous-pass nuance, F-6 stale harness, re-verification paragraph) | LOW | **Resolved:** §12.1 wording corrected to match the reviewer's explanation |
| N-5 no repo regression tests for F-26/F-27 (probe-verified only) | LOW | **Resolved:** `test_stdin_write_timeout_kills_stalled_adapter` (stalled-reader mode, bounded write, kill asserted) and `tests/integration/test_jobs.py::test_shutdown_is_bounded_while_job_running` added |
| N-6 `RELEASE_PROCESS.md` CI-matrix description stale | LOW | **Resolved:** updated to 3.11–3.14 |
| N-7 uncommitted cosmetic audit-register change at review time | INFO | **Resolved:** committed with the review dispositions |

## 13. Final verdict

**READY for release** (local distribution; no external publication without owner
approval), as of 2026-12-10 after the §12 corrections, re-verification and the
independent review of §12.2.

Basis (all re-run after the final correction commit):

- Full suite **139 passed** with Godot e2e enabled (`CONTINUITYLAB_GODOT_BIN` set).
- Adversarial suite **143 passed / 6 failed**, the six being exactly the
  assertions that documented the fixed defects (review N-4 explains each).
- Release gate: block path exit 1 (v1.1 regression blocked), pass path exit 0
  (v1.2 requirement passes), both with the real Godot binary.
- Packaged releases: fresh isolated venvs from the rebuilt wheel and sdist both
  serve the bundled dashboard; sdist is 145 entries with zero private-path leaks.
- Independent specialist review of the correction diff: **APPROVE WITH
  COMMENTS**; every comment (N-1..N-7) resolved in §12.2.
- Security probes: Host validation, contract-ref containment, body cap, limit
  clamps, bounded adapter IO and job shutdown all verified live.

Residual documented limitations (deliberate, not defects): the 16 algorithmic
edges in ARCHITECTURE §15; the local-trust boundaries in SECURITY §4 (including
the unauthenticated loopback API and trusted-user fixture import paths); the
informational save/reload drift design decision (ARCHITECTURE §5.3).

Conditions for future releases: keep the CI matrix (3.11–3.14), `uv.lock` and
the release-gate workflow green; re-run the §12.1 re-verification set after any
change to packaging, verdict logic, adapter IO or API surface.