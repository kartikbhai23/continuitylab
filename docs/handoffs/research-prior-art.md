# Handoff record: research-prior-art (agent-1)

**Owner:** agent-1 (research specialist, delegated by lead)
**Updated:** 2026-12-10T13:13:28+05:30
**Status:** complete

## Current objective

Produce `docs/PRIOR_ART.md` for ContinuityLab: a verified prior-art review covering nine areas — (1) SaveCompat, (2) Godot Demo Recorder, (3) Desync Doctor, (4) Quest'n'Click, (5) differential testing + game applications, (6) model-based testing + game applications, (7) stateful property-based testing, (8) delta debugging (ddmin + successors), (9) game save migration testing. Required structure: title, date 2026-12-10, purpose, method (verified vs not), per-project sections, comparison table, "ContinuityLab's specific contribution" (hedged, no global novelty claims), "Gaps and risks", references. All claims must be backed by actually retrieved documentation; nothing fabricated.

## Completed work

- [x] Read project context: `README.md`, `PROJECT_CHARTER.md`, `AGENTS.md` (positioning, goals, non-goals, invariants).
- [x] Verified all four named projects against primary sources (repo pages, raw READMEs, GitHub API):
  - **SaveCompat** = `KanadeK/savecompat` (MIT, Node 20+, JSON-save migration CI; declarative migration DSL; preservation rules; semantic diffs; HTML/JSON reports; scope: JSON only, no gameplay execution). Also `freeciv/freeciv` `server/savegame/savecompat.c` (GPL-2.0, in-engine migration practice, not a tool).
  - **Godot Demo Recorder** = two distinct repos: `jfmherokiller/godot-demo-recorder` (MIT; tick-by-tick input record/replay, `.gddemo`, state-watch CSV traces + first-desync-tick checksum, TAS stepping, Python CLI, Godot 4.3+) and `ro-nan/godot-demo-recorder` (no license, C++, session recording + server playback). Related: `playcal` (PyPI 0.2.2, no license stated; input replay + mark comparison for Unity/Godot). Asset-store claim in jfmherokiller's README NOT confirmed on store.godotengine.org (searched 2026-12-10).
  - **Desync Doctor** = `KanadeK/desync-doctor` (MIT; paired NDJSON trace comparison, first divergent frame/field via JSON Pointer + SHA-256 checksums, cause ranking, bounded delta debugging of failing inputs, JSON/HTML/MD/JUnit reports, Godot 4 + Unity capture guides; its `docs/COMPETITOR_SCAN.md` 2026-07-28 lists GGPO/GGRS/NetplayJS/netfox/Frame Perfect/Elympics — cited as their scan, not independently verified). Name collision: "Desync Docs" gitbook = cheat product, unrelated.
  - **Quest'n'Click** = `Quest-n-Click/quest-n-click` (MIT, TypeScript, created 2026-10-02, 20★; SCUMM-style engine; validator + solver `--prove` that "explores every reachable state and fails on a dead end"; reference game proved in 288 states; "saves that load across versions" shipping claim). `wanoo/quest-n-click` resolves to same repo (transfer).
- [x] Researched the five approach areas with verified citations (full list in `docs/PRIOR_ART.md` §8):
  - Differential testing: McKeeman DTJ 1998 + US5754860; Castellano et al. ASE 2022 (game agents); Go multi-agent differential testing FaSE4Games 2025; SAGE arXiv:2512.00560 (accepted at Automated Software Engineering journal; diff-Qlearning baseline — original citation NOT independently identified, SAGE ref [44]); patents CN122045036A (Fujian TQ Digital, cross-version regression, filed 2025-12-30) and CN115510454A (NetEase, recorded player control data).
  - MBT: Utting/Pretschner/Legeard taxonomy STVR 2012; Prasetya "Model-Based Testing Computer Games: Does It Work?" ICSTW 2025 pp. 85–92; AI-driven game testing survey (IEEE 11712397).
  - Stateful PBT: Hypothesis stateful docs (v6.170.38, MPL-2.0; RuleBasedStateMachine/invariants/shrinking); quickcheck-state-machine (Hackage 0.10.4, BSD-3-Clause; Erlang QuickCheck lineage per its docs).
  - Delta debugging: Hildebrandt & Zeller ISSTA 2000 + Zeller & Hildebrandt TSE 2002 + 2025 TSE retrospective; HDD (Misherghi & Su ICSE 2006); HDD-with-Hoisting (arXiv 2104.03637); C-Reduce (Regehr blog 2019); cause reduction (Survey of Compiler Testing). Desync Doctor applies bounded dd to input shrinking.
  - Save migration testing: SaveCompat; Save Compatibility Tester (Kordzor, $19.99, Unity 6000.5.4, v1.0 Oct 2026, "Created with AI" label); Save Compatibility Lab (Bjorvand, $69.99, docs fetched from bjorv.com); Godot Save Shape Check (Karrden, MIT, editor plugin + Python CLI + GitHub Action; explicitly disclaims proving "gameplay still works"); FreeCiv savecompat.c; Unreal SavedDataVersion/FCustomVersion/HandlePostLoad (Epic docs); VCMI forum evidence.
- [x] Wrote `docs/PRIOR_ART.md` (322 lines) with all required sections: purpose, method, per-project sections (§3), approaches (§4), comparison table (§5), hedged contribution statement (§6), gaps and risks (§7), references (§8).
- [x] Verified deliverable exists and is well-formed (`wc -l`, header check); confirmed via `git status` that only `docs/PRIOR_ART.md` was added by me (other untracked files belong to other agents).

## Modified files

- `docs/PRIOR_ART.md` — created (the sole deliverable; 322 lines).
- `docs/handoffs/research-prior-art.md` — created (this record; mandated by AGENTS.md persistent-memory policy and lead's message of 2026-12-10).

## Technical decisions

- **Verification standard:** a project counts as verified only if its repo/package/docs page was retrieved and read directly; facts from search snippets only are marked "via search snippet" in the document (e.g. Save Compatibility Tester description, CN115510454A first page).
- **No "no public evidence" entries needed:** all four named projects resolved to real projects; ambiguities (two godot-demo-recorder repos, SaveCompat name collision with FreeCiv internals, Desync Doctor vs cheat "Desync Docs", wanoo→Quest-n-Click transfer) are documented per section instead.
- **Hedged novelty claim:** §6 states the contribution as an absence-of-evidence claim bounded by the searches performed, explicitly listing the closest partial combinations (KanadeK portfolio, Unity/Godot save tools, SAGE/diff-Qlearning research line, CN122045036A) rather than claiming global novelty.
- **Search tooling:** built-in `web_search` + local SearXNG (`http://127.0.0.1:8888/search?q=…&format=json`) + GitHub REST API + direct fetches; GitHub HTML pages truncate in fetchers, so raw READMEs and API endpoints were used.

## Test results

n/a — research/documentation task; no code executed. Deliverable verification:

```
$ wc -l docs/PRIOR_ART.md
322 docs/PRIOR_ART.md
$ git status --porcelain | grep PRIOR_ART
?? docs/PRIOR_ART.md
```

## Unresolved issues

- **diff-Qlearning original citation** not independently identified (only SAGE's description + ref [44]); impact: minor — cited as described by SAGE with caveat.
- **jfmherokiller Godot Asset Store listing** not confirmed (README claims it; store search found nothing under that name on 2026-12-10); impact: minor — GitHub repo verified, store claim marked unverified in the doc.
- **Save Compatibility Tester listing description** came from a search snippet (page description block didn't render in direct fetch); impact: minor — marked as such in the doc.
- **Patent landscape not exhaustively searched** (only directly relevant records inspected); impact: §7 recommends a formal patent-landscape review before filing/commercialisation.

## Exact next steps

1. Lead: review `docs/PRIOR_ART.md`; integrate key positioning findings into `DEVELOPMENT_STATUS.md` and an ADR if desired (e.g. ADR on differentiation from SaveCompat/Desync Doctor portfolio).
2. Lead: commit `docs/PRIOR_ART.md` + this handoff at a verified milestone (per AGENTS.md rule 10; I did not commit — commits are the orchestrator's job and require owner approval for publication).
3. Optional future research if positioning changes: watch `KanadeK/savecompat` and `KanadeK/desync-doctor` for gameplay-execution extensions; re-check Unity/Godot asset stores for tools crossing from save-shape checking into gameplay checks; identify diff-Qlearning's original paper for a complete citation.

## Verified vs unfinished

**Verified:** all nine areas covered with primary-source evidence; `docs/PRIOR_ART.md` written with required structure (title, date 2026-12-10, purpose, method, per-project sections, comparison table, hedged contribution, gaps/risks, references); every URL in §8 was actually inspected; licenses verified via README/API/package metadata (MIT: SaveCompat, Desync Doctor, Quest'n'Click, jfmherokiller recorder, Godot Save Shape Check; GPL-2.0: FreeCiv; MPL-2.0: Hypothesis; BSD-3: quickcheck-state-machine; none stated: ro-nan recorder, playcal).
**Unfinished:** nothing outstanding for this task. The four "unresolved issues" above are documented limitations of the research scope, not incomplete work.

## Key reference URLs (resumable index)

Full annotated list in `docs/PRIOR_ART.md` §8. Most load-bearing:
- <https://github.com/KanadeK/savecompat> · <https://github.com/KanadeK/desync-doctor> · <https://github.com/jfmherokiller/godot-demo-recorder> · <https://github.com/ro-nan/godot-demo-recorder> · <https://github.com/Quest-n-Click/quest-n-click>
- <https://assetstore.unity.com/packages/tools/utilities/save-compatibility-tester-save-migration-regression-testing-402638> · <https://bjorv.com/assets/save-compatibility-lab/docs/> · <https://store.godotengine.org/asset/karrden/godot-save-shape-check/>
- <https://hypothesis.readthedocs.io/en/latest/stateful.html> · <https://hackage.haskell.org/package/quickcheck-state-machine>
- <https://dl.acm.org/doi/abs/10.1145/347324.348938> (ddmin ISSTA 2000) · <https://dl.acm.org/doi/pdf/10.1145/3705305> (HDD citations)
- <https://arxiv.org/abs/2512.00560> (SAGE) · <https://ieeexplore.ieee.org/abstract/document/10962518> (MBT games ICSTW 2025) · <https://eureka.patsnap.com/patent/CN122045036A> (cross-version regression patent)
