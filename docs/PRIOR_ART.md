# ContinuityLab — Prior Art Review

**Date:** 2026-12-10
**Scope:** Open-source projects, academic approaches and commercial tools relevant to cross-version gameplay compatibility testing, save-migration validation, behavioural regression detection, bounded scenario exploration, and failure minimisation.
**Status:** Verified research snapshot. Every claim below links to a URL actually inspected; claims that rest only on search-result snippets or that could not be fully verified are marked as such. This document is not a legal opinion and not an exhaustive landscape survey.

---

## 1. Purpose

ContinuityLab is a local-first, cross-version gameplay compatibility laboratory. Given a baseline game version, a candidate game version and a historical save fixture, it starts isolated instances of both versions, loads/migrates the save, executes equivalent semantic gameplay actions, collects structured observations, compares them against declarative behavioural compatibility contracts, finds the first meaningful divergence, explores alternative continuations within bounded limits, minimises failing action sequences (delta-debugging style), and exports reproducible regression evidence. Intentional gameplay changes are distinguished from unintended regressions via explicit contract waivers.

This document surveys what already exists in the problem space so that ContinuityLab's positioning is honest: what is genuinely new in the combination, what is established technique re-applied, and what risks (overlap, redundancy, patent exposure) a reviewer should know about.

## 2. Method

Research performed 2026-12-10 using:

- **Built-in web search** (`web_search`) with targeted queries per area, plus a **local SearXNG metasearch** instance (`http://127.0.0.1:8888/search?q=…&format=json`) for several queries.
- **Primary-source retrieval** (`web_fetch` / `curl`) of: GitHub repository pages and raw READMEs, the GitHub REST API (repo metadata, licenses, README content), official documentation sites (Hypothesis, Epic Games/Unreal, Godot docs), Hackage and PyPI package metadata, arXiv/ACM/IEEE abstract pages, Unity Asset Store and Godot Asset Store listing pages, and patent records (Google Patents, Patents Eureka, patentimages PDFs).
- **Verification standard:** a project is treated as *verified* when its repository/package/documentation page was retrieved and its described capabilities, license and scope read directly. Facts taken only from search-result snippets (e.g. some Asset Store descriptions that did not render in a direct fetch) are marked "via search snippet". Inferences are labelled as inferences.
- **Named-project checks:** for each of the four named projects in the task (SaveCompat, Godot Demo Recorder, Desync Doctor, Quest'n'Click) I searched for the exact name, checked GitHub (including the GitHub search API), and checked relevant asset stores. All four resolved to real, inspectable projects; ambiguities and name collisions are documented per section. No "no public evidence found" outcome was required, but the searches attempted for each are recorded so the result is reproducible.

**Not covered / limits:** proprietary internal tooling of game studios, private asset-store ecosystems beyond the public Unity/Godot stores, the full patent landscape (only directly relevant records were inspected), and non-English-language tooling beyond what search surfaced. Absence of evidence in this document is not evidence of absence.

---

## 3. Named projects

### 3.1 SaveCompat

**What exists under this name (verified):**

1. **KanadeK/savecompat** — <https://github.com/KanadeK/savecompat> (README retrieved in full; live example report at <https://kanadek.github.io/savecompat/>).
   - **What it is:** "Engine-agnostic compatibility CI for structured game saves." A real CLI and TypeScript library (Node.js 20+), MIT licensed ("MIT © Vesper"), with CI badges and a published release process.
   - **What it actually does:** Turns old JSON saves into a test corpus; migrates each fixture through every declared version step; validates the original file and every intermediate migration result with JSON Schema; checks *preservation rules* (that IDs, XP, world seeds, unlocks or other critical values survived); produces game-aware semantic diffs (inventory/entity arrays matched by stable IDs rather than noisy positions); emits stable exit codes, JSON results and a single-file HTML report for CI. Migrations are a declarative JSON DSL (`set-default`, `set`, `rename`, `copy`, `delete`, `coerce`, `clamp`, `map-enum`, `ensure-array`, `map-items`) — explicitly "data, not executable JavaScript". Commands: `doctor`, `check`, `migrate`, `diff`, `init`. GitHub Actions workflow documented.
   - **Stated scope limits (from README):** targets structured JSON saves only; "does not decrypt, decompress, or reverse engineer proprietary binary formats"; validates local files only, no telemetry.
   - **License:** MIT.
   - **Overlap with ContinuityLab:** Strong conceptual overlap on the *save-compatibility question* ("can every save format we have shipped reach the new format without becoming invalid or losing player progress?"), on corpus-of-historical-saves testing, on declarative non-executable rule files, and on CI release gating with stable exit codes.
   - **Meaningful differences:** SaveCompat validates *save data* through migration; its README documents no execution of the game itself and no behavioural/continuation checks. ContinuityLab's core question is one step further: after migration, does *gameplay continue correctly* (quests, abilities, regions, inventory semantics) when equivalent semantic actions are executed in both versions, judged against declarative behavioural contracts with waivers. SaveCompat's "preservation rules" are data-preservation assertions over the save JSON, not behavioural contracts over gameplay observations.
   - **Note:** the repository contains a `docs/RESEARCH.md` ("Opportunity research"), indicating the author did their own prior-art work; I did not retrieve its contents.

2. **FreeCiv `savecompat.c`** — <https://github.com/freeciv/freeciv> (repo license GPL-2.0 via GitHub API; file header retrieved: GPL v2-or-later).
   - **What it is:** Not a standalone tool. FreeCiv's in-engine savegame compatibility layer: `compat_load_<version>()` functions that load saves from older game versions (e.g. commit "savecompat: Add wlcb for all cities" — a mandatory field whose absence "lead to savegame loading failure"). Visible in Debian sources and FreeCiv redmine patches.
   - **Relevance:** Evidence of the *practice* of versioned savegame migration in a long-lived open-source strategy game, and of the failure mode ContinuityLab targets (a missing field breaking old-save loading). It is migration mechanics, not testing tooling.

3. **Name collisions:** Unity Asset Store listings "Save Compatibility Tester" and "Save Compatibility Lab" (see §5.9) use similar naming; a Lethal Company mod named "CompatibleSaves" (Thunderstore, via search snippet) is unrelated UI-popup removal.

**Searches attempted:** `"SaveCompat" save compatibility`, `SaveCompat savecompat github`, SearXNG `"SaveCompat" save compatibility`. Results above.

### 3.2 Godot Demo Recorder

**What exists under this name (verified):** two distinct GitHub repositories share the name; neither is an official Godot Foundation project.

1. **jfmherokiller/godot-demo-recorder** — <https://github.com/jfmherokiller/godot-demo-recorder> (README retrieved via GitHub API; license MIT per GitHub API; 0 stars at search time).
   - **What it is:** "Half-Life-style demos for Godot 4": records every player input tick-by-tick into a small plain-text file (`.gddemo`), then plays it back deterministically — in the editor, in a shipped build, or headless on a CI box.
   - **What it actually does:** Records both action states (`is_action_pressed`, analog strength) and raw `InputEvent`s (keys, mouse, joypad, touch), so games reading `_input`/`_unhandled_input` replay too; `just_pressed`/`just_released` land on the same tick on playback. Optional *state watches* produce a per-tick CSV trace plus a checksum that detects the first desynced tick on playback. Debug pause and single-tick stepping (TAS-style input entry) while recording and playing. A stdlib-only Python CLI provides timelines, per-tick input tables, building demos from tables, and diffing traces. Requires Godot 4.3+ (refuses to start on 4.2 due to a tick-offset issue); test suite passes on 4.3 and 4.7.2. CLI flags include `--demo-record`, `--demo-play`, `--demo-trace`, `--demo-quit`.
   - **License:** MIT.
   - **Asset-store claim (unverified):** the README says to "Get the addon from the Godot Asset Store (search for *Demo Recorder*)"; a search of `store.godotengine.org` on 2026-12-10 did not surface an asset by that name (only an unrelated "GhostTrail" matched). The GitHub repository itself is verified; the asset-store listing is not.
   - **Overlap with ContinuityLab:** Deterministic input recording/replay with state-trace divergence detection is adjacent machinery: it can reproduce a gameplay session and localise the first divergent tick.
   - **Meaningful differences:** It replays *raw input* for a single recorded session; it has no notion of historical save fixtures, save migration, semantic actions, cross-version comparison, or behavioural contracts. Its divergence detection is state-checksum based within one replay, not contract evaluation across two game versions.

2. **ro-nan/godot-demo-recorder** — <https://github.com/ro-nan/godot-demo-recorder> (metadata via GitHub API; created 2026-09-27; language C++; **no license stated**; 0 stars).
   - **What it is:** "A game-agnostic demo recorder for Godot" that records gameplay sessions and uploads them to a server for later playback and analysis.
   - **What it actually does:** Frame-based session recording (~380 KB for a 12 s recording, lossless 60 FPS), scrubbing (`scrub_to_frame`), multiple camera angles, custom debugging variables, instant-replay/cheat-detection/playtesting/debugging use cases. Documented limitation: scripts that interfere with replay must be disabled during recording.
   - **Overlap:** Gameplay session capture for debugging.
   - **Differences:** This is a recording/review tool (video-like replay of sessions), not deterministic semantic-action replay, and not a regression-testing instrument. No license stated — reuse would require clarification.

**Related verified finds in the same space:**

- **playcal** — <https://pypi.org/project/playcal/> (PyPI JSON API: version 0.2.2, author Rızgar Ozan, **no license stated on PyPI**). Summary: "One toolkit for AI agents building games: a reliable edit-settle-verify loop, and bot playtests calibrated against real players." A PyPI page snippet (via search result) documents `playcal replay`: "Record a session's input once, then play it back after every change and see whether the game still does the same thing", with `PlaycalReplay.Mark(...)` values "compared frame by frame" and divergence reported per frame (e.g. "frame 150: expected x=0.181579992 … got x=0.150087655"); works with Unity or Godot on a live Editor. This is input record/replay *regression checking* — close in spirit to ContinuityLab's "execute equivalent actions, compare observations", but at the raw-input level within one project, without save fixtures or cross-version save migration.
- **Research mapping:** Mioto & Petrillo, "A Mapping of Recording-based Game Test Automation Tools", GAS 2025 (2025 IEEE/ACM 9th International Workshop on Games and Software Engineering), DOI 10.1109/GAS66647.2025.00006 — maps 20 record-and-replay game-testing tools from industry blogs into game-specific and general-purpose categories (verified via ACM DL abstract page). Confirms record/replay is an established game-testing pattern.
- Godot's own documentation covers *movie making* (offline rendering, <https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html>) — video capture, not deterministic input replay; not a compatibility tool.

**Searches attempted:** `"Godot Demo Recorder"`, `Godot demo recorder addon`, `godot asset library demo recorder`, GitHub search API `demo recorder godot` and `godot input recorder replay`, Godot store search. Results above.

### 3.3 Desync Doctor

**What exists (verified):**

- **KanadeK/desync-doctor** — <https://github.com/KanadeK/desync-doctor> (README retrieved in full; MIT license per README badges and text; Node.js 20+, zero runtime dependencies; live report viewer at <https://kanadek.github.io/desync-doctor/>).
  - **What it is:** "Find the first bad frame, the first bad field, and the smallest input sequence that makes a deterministic game simulation diverge." An engine-agnostic diagnostic companion for *deterministic simulation* divergence (rollback/lockstep/replay contexts), focused on the artifact after a failure rather than on networking.
  - **What it actually does:** Compares newline-delimited JSON (NDJSON) traces without loading proprietary engines; verifies canonical SHA-256 checksums; finds the first missing or mismatched frame and the previous matching frame; diffs nested objects/arrays using JSON Pointer paths; narrows failures by optional subsystem checksums; ranks common causes (wall clock, RNG state, iteration order, float drift, capture gaps); probes JavaScript simulation adapters under deliberately different clock and ambient-random profiles; **shrinks a reproducible failing input sequence with bounded delta debugging**; writes JSON, HTML, Markdown and JUnit reports; includes a static, local-only report viewer. Commands: `validate`, `analyze` (exit 0 = sync, 1 = divergence), `probe`, `shrink`, `demo`. Stable exit codes (0/1/2/3). Engine integration guides exist for Godot 4 and Unity trace capture; any engine that can write UTF-8 NDJSON can use `analyze`. Bundled "Neon Arena" simulation demonstrates a real clock-leak detection and input minimisation (90 → 1 input frames).
  - **Its own landscape scan:** `docs/COMPETITOR_SCAN.md` (retrieved; dated 2026-07-28) lists GGPO (~3.5k stars), GGRS (~670), NetplayJS (~570), netfox rollback lab, Frame Perfect (commercial hosted service) and Elympics Simulation Analyzer as adjacent tools, and states that exact repository-name searches "did not reveal an existing game-development tool with this product scope on the research date". I read this as the author's cross-reference; I did not independently verify those projects' star counts or features beyond what this document states.
  - **License:** MIT.
  - **Overlap with ContinuityLab:** Direct overlap on two components: *first-divergence localisation* (first bad frame/field) and *delta-debugging-style minimisation* of a failing input sequence. Both are also in ContinuityLab's scope.
  - **Meaningful differences:** Desync Doctor diagnoses divergence between *paired traces of one deterministic simulation* (peers, or ambient-condition probes) — it does not load historical saves, does not migrate saves, does not compare a baseline game version against a candidate game version, and has no behavioural-contract/waiver model. Its oracle is "the two traces disagree", not "a declared compatibility contract is violated". It is a desync/determinism diagnostic, not a cross-version gameplay compatibility laboratory.
- **Name collision (verified via search snippets, not deeply inspected):** "Desync Docs" at <https://desync-4.gitbook.io/desync-docs/> is documentation for a game-cheat/HWID-spoofing product (SPOOFER features, anti-cheat coverage claims, FPS-drop support workflows). It is unrelated to developer-facing desync diagnosis and should not be confused with KanadeK/desync-doctor.

**Relationship note:** Desync Doctor and SaveCompat are both by the same GitHub author (KanadeK) and read as a coherent portfolio: save-migration CI + trace-divergence diagnosis. Together they cover a surprising amount of ground adjacent to ContinuityLab, but neither executes gameplay continuation from a migrated save. See §7 (Gaps and risks).

**Searches attempted:** `"Desync Doctor"`, `"desync doctor" debug multiplayer`, SearXNG `"Desync Doctor"` and `Desync Doctor diagnosis`. Results above.

### 3.4 Quest'n'Click

**What exists (verified):**

- **Quest-n-Click/quest-n-click** — <https://github.com/Quest-n-Click/quest-n-click> (README retrieved via GitHub API; metadata via GitHub API: MIT license, TypeScript, created 2026-10-02, 20 stars, pushed 2026-12-07; homepage <https://quest-n-click.github.io/quest-n-click/>; demo <https://quest-n-click.cleverapps.io/demo/>). The earlier-looking URL `wanoo/quest-n-click` resolves to the same repository (GitHub API returned `Quest-n-Click/quest-n-click` for it), i.e. one canonical project, not two.
  - **What it is:** "A point-and-click adventure engine for the browser" — mobile-first, SCUMM-style. Games are written as data (plain TypeScript objects: rooms, items, characters, conversations, puzzles), shaped in a visual Studio, and shipped as an installable offline PWA.
  - **What it actually does (testing-relevant):** A validator (`npm run validate`) finds broken references and missing lines; a **solver** (`npm run solve`, `npx quest-n-click solve --prove`) "explores every reachable state and fails on a dead end" — i.e. it plays the real engine until it reaches an ending, or proves that no player can get stuck. The README reports 4160 unit test declarations and a reference game "proved in 288 states". Shipping features include "saves that load across versions" (a claim; I found no dedicated cross-version save-regression tooling in the repository beyond this statement).
  - **License:** MIT.
  - **Overlap with ContinuityLab:** The solver is prior art for *exhaustive/bounded state exploration of a game's reachable state space* with dead-end (stuck-player) detection — conceptually related to ContinuityLab's bounded scenario exploration with honest completeness reporting. Quest progression and save slots are domain concepts shared with ContinuityLab's demo game.
  - **Meaningful differences:** Quest'n'Click verifies *completability of a single authored game* at authoring time; it does not compare two game versions, does not load historical save fixtures into a candidate build, and has no behavioural-contract/waiver model. Its exploration serves "can this game be finished?", not "did this update break an existing save's continuation?".

**Searches attempted:** `"Quest'n'Click" quest testing tool`, SearXNG and web search for the name; GitHub API for both `wanoo/quest-n-click` and `Quest-n-Click/quest-n-click`; wiki pages `EN-Start-What-It-Is` and `EN-Studio-Language-And-Objectives` (via search snippets). Results above.

---

## 4. Approaches and literature

### 4.1 Differential testing (concept + game applications)

**Concept (verified):**

- W. M. McKeeman, "Differential Testing for Software", *Digital Technical Journal* 10(1):100–107, 1998 — verified via DBLP (<https://dblp.org/rec/journals/dtj/McKeeman98.html>).
- US Patent 5,754,860: "Method and apparatus for software testing using a differential testing technique to test compilers" (McKeeman, Reinig, Payne; filed 1996-07-23, granted 1998-05-19, assigned to Digital Equipment Corporation) — verified via <https://patents.google.com/patent/US5754860> and the patent PDF. Core idea: run two or more implementations with generated conforming inputs and compare outputs; a difference indicates a bug in at least one implementation, without needing an external oracle.
- The technique has been widely applied (compilers, JavaScript engines, JVMs, ML libraries); a 2024 ASILOMAR-area paper snippet (<https://mlsec.de/docs/2024b-asiaccs.pdf>, via search result) summarises this history.

**Game-testing applications (verified):**

- Castellano, Zhang, Arcaini, Takisaka, Ishikawa, Ikehata, Iwakura, "Explaining the Behaviour of Game Agents Using Differential Comparison", ASE 2022 (37th IEEE/ACM International Conference on Automated Software Engineering), DOI 10.1145/3551349.3560503 (verified via ACM DL mirror and CiNii/researchmap records; includes Konami Digital Entertainment). Compares *different agents* (DRL game agents) via differential comparison to explain behaviour — inspired by, but distinct from, classical version-vs-version differential testing.
- Song, Zhang, Arcaini, Ishikawa, Liu, Du, "Multi-Agent Differential Testing for the Game of Go", FaSE4Games 2025 workshop (at FSE 2025), pp. 1453–1460 (verified via researchmap record).
- **SAGE**: Cai, Li, Li, Mao, Zhang, Tei, "SAGE: Semantic-Aware Gray-Box Game Regression Testing with Large Language Models", arXiv:2512.00560 (v1 2025-11-29, v2 2026-06-18; "accepted by Automated Software Engineering journal" per the arXiv page; verified via <https://arxiv.org/abs/2512.00560> and the ar5iv/HTML full text). Gray-box regression testing for game environments: LLM-guided RL exploration generates test suites, semantic multi-objective optimisation compacts them, and LLM analysis of update logs prioritises tests relevant to version changes. Evaluated on Overcooked Plus and Minecraft across version transitions (V1→V2, V2→V3). Its baselines include **diff-Qlearning** — described in SAGE as "a regression-specific RL approach … Each episode is executed under both the old and new versions of the game, and behavioral discrepancies — such as differences in rewards, state transitions, or violation of pre-defined rules — are used to reinforce states that may indicate bugs introduced during version updates". *Caveat:* the original diff-Qlearning paper is SAGE reference [44]; I could not independently identify that citation from the retrieved HTML, so its full bibliographic details are unverified here.
- **Patent CN122045036A**, "Regression testing method and system for cross-version game" (applicant FUJIAN TQ DIGITAL; application CN202512027059.0; filed 2025-12-30; published 2026-05-15; IPC G06F11/3668; verified via <https://eureka.patsnap.com/patent/CN122045036A>): launches old- and new-version games simultaneously with the *same random seed and same script*, collects images, audio and physical events in the same frame from both, fuses them through a feature-alignment encoding network for multimodal difference calculation, and on exceeding an anomaly threshold performs abnormal positioning and playback. Its background section explicitly frames traditional cross-version regression as screenshot-pixel comparison/template matching. This is the closest patent-level prior art to ContinuityLab's overall dual-version launch-and-compare loop — but it compares *presentation-layer* signals (image/audio/physics), not semantic gameplay state against declarative contracts, and is not save-fixture centric.
- **Patent CN115510454A** (applicant 网易(杭州)网络有限公司 / NetEase (Hangzhou) Network Co., Ltd.; application 202211249277.9; filed 2022-10-12; verified via the first page of the patent PDF at patentimages.storage.googleapis.com): obtains *real player control data* from reference versions of games, processes it into test-case sets, and loop-tests target game versions against those cases with monitoring and repair. Relevant as evidence that "replay recorded player behaviour against new versions" is an actively patented practice in the industry.

**Relation to ContinuityLab:** ContinuityLab is a differential-testing-shaped instrument (same inputs into two versions, compare outputs) but with three distinguishing features I found no precedent for in the retrieved material: (a) the inputs originate from *historical save fixtures* migrated into each version; (b) the comparison oracle is *declarative behavioural contracts with explicit waivers*, not raw output equality; (c) divergences are *minimised* to reproducible evidence. The patent CN122045036A and the SAGE/diff-Qlearning line show that cross-version behavioural comparison for games is a recognised problem space.

### 4.2 Model-based testing (concept + game applications)

**Concept (verified):**

- M. Utting, A. Pretschner, B. Legeard, "A taxonomy of model-based testing approaches", *Software Testing, Verification and Reliability* 22(5):297–312, 2012, DOI 10.1002/stvr.456 (verified via Wiley page and QUT ePrints PDF). MBT derives test cases from explicit behaviour models of the system under test and/or its environment; the taxonomy characterises approaches across key dimensions.

**Game applications (verified):**

- I.S.W.B. Prasetya, "Model-Based Testing Computer Games: Does It Work?", ICSTW 2025 (IEEE International Conference on Software Testing, Verification and Validation Workshops), pp. 85–92, DOI 10.1109/ICSTW64639.2025.10962518 (verified via IEEE Xplore abstract, Scopus and Semantic Scholar records). Proposes predicate-based modelling coupled with on-line test generation for computer games, delegating hazards/obstacles to intelligent agents to keep the model clean; discusses the MiniDungeon game. The abstract notes that "the highly dynamic nature of computer games makes it challenging for modeling" and that MBT's application to games "has not been much studied".
- "A Survey of AI-Driven Automated Game Testing Frameworks and Approaches" (IEEE, 2026, document 11712397; verified via IEEE abstract snippet) surveys RL, imitation learning, model-based testing and hybrid exploratory approaches for game testing.

**Relation to ContinuityLab:** ContinuityLab's declarative behavioural contracts are deliberately *not* a full executable MBT model. Contracts express expected invariants ("completed quests stay completed") as data, checked against observed behaviour from executed scenarios; no model is built and no tests are generated *from* a model. This is a meaningful difference: MBT's power and cost both come from the model; ContinuityLab trades model fidelity for low integration cost (an adapter protocol) and for a regression oracle that is the *baseline version's own behaviour* plus declared waivers. The Prasetya paper's finding that game modelling is hard supports ContinuityLab's choice of contract-based checking over model-based test generation.

### 4.3 Stateful property-based testing

**Verified:**

- **Hypothesis** (Python; MPL-2.0 — license verified via the Debian `python-hypothesis` copyright file and packaging metadata) provides *stateful testing*: "You specify a number of primitive actions that can be combined together, and then Hypothesis will try to find sequences of those actions that result in a failure." The `RuleBasedStateMachine` API supplies `@rule` actions, `Bundle` strategies for state-dependent data flow, `@initialize`, `@precondition` and `@invariant` (checked after every step); failures are shrunk to short, copy-pasteable action programs. Documentation inspected: <https://hypothesis.readthedocs.io/en/latest/stateful.html> (version 6.170.38 at retrieval).
- **quickcheck-state-machine** (Haskell; BSD-3-Clause — verified on the Hackage package page) — <https://hackage.haskell.org/package/quickcheck-state-machine> (version 0.10.4): "Test monadic programs using state machine based models … lets the user specify the correctness by means of a state machine based model using pre- and post-conditions … you get testing for race conditions for free." Its documentation states that "the combination of state machine based model specification and property based testing first appeared in Erlang's proprietary QuickCheck" (Quviq EQC lineage; I did not separately inspect Quviq's commercial docs).

**Relation to ContinuityLab:** This is the closest *methodological* analogue to ContinuityLab's bounded scenario exploration + contract checking: generate sequences of stateful actions against a system, check invariants after each step, shrink failing sequences. ContinuityLab applies the pattern with three differences: (1) the system under test is a *running game version* reached through an adapter protocol, not an in-process API; (2) the oracle is *cross-version* — baseline behaviour plus declarative contracts — rather than a single implementation against a hand-written model; (3) contracts are *declarative data with waivers* (no code execution in contract files), whereas Hypothesis invariants and qsm pre/postconditions are code. ContinuityLab's exploration is also bounded and seeded with honest completeness reporting, matching the stateful-exploration literature's practical constraints.

### 4.4 Delta debugging (ddmin and successors)

**Verified:**

- **Origin:** R. Hildebrandt, A. Zeller, "Simplifying failure-inducing input", ISSTA 2000, DOI 10.1145/347324.348938 (verified via ACM DL abstract): the delta debugging algorithm generalises and simplifies a failing test case to a minimal failing input; case study reduced a Mozilla crash from 95 user actions to 3 relevant actions and 896 lines of HTML to 1 line, using 139 automated test runs. Extended in A. Zeller, R. Hildebrandt, "Simplifying and Isolating Failure-Inducing Input", *IEEE Transactions on Software Engineering* 28(2), 2002, DOI 10.1109/32.988498 (verified via abstract mirror). A 2025 retrospective, "Simplifying and Isolating Failure-Inducing Input: A Retrospective on Delta Debugging" (*IEEE TSE*, document 10859156), traces the technique to Zeller's 1997 PhD thesis on software versioning (baseline + deltas).
- **Successors:** G. Misherghi, Z. Su, "HDD: Hierarchical Delta Debugging", ICSE 2006, pp. 142–151, DOI 10.1145/1134285.1134307 (verified via multiple citation records) — exploits input structure (tree/CFG levels) to reduce faster than structure-agnostic ddmin. "Extending Hierarchical Delta Debugging with Hoisting" (arXiv:2104.03637; IEEE document 9463050, 2021) continues this line. **C-Reduce** (J. Regehr et al.; "Design and Evolution of C-Reduce (Part 1)", <https://blog.regehr.org/archives/1678>, 2019) applies the reduction paradigm to C/C++ compiler-bug test cases via a fixpoint of modular transformations. "A Survey of Compiler Testing" (ACM, DOI 10.1145/3363562) notes *cause reduction* (Groce et al.) as a generalisation of delta debugging that retains coverage.
- **Application in the games space (verified):** Desync Doctor (§3.3) "shrinks a reproducible failing input sequence with bounded delta debugging" and demonstrates 90 → 1 input-frame minimisation in its bundled simulation.

**Relation to ContinuityLab:** ContinuityLab's regression minimisation is a direct application of the ddmin family to *semantic gameplay action sequences* extracted from save-driven scenarios, with each candidate validated in a fresh isolated run. The algorithm is established prior art; ContinuityLab's contribution here is the application domain and the isolation/validation discipline, not a new reduction algorithm. The charter's honesty invariant ("local minimisation is never presented as a proven global minimum") matches the literature's understanding that ddmin yields minimal-but-not-necessarily-globally-minimal inputs.

### 4.5 Game save migration testing (tools and practices)

This is the area most directly adjacent to ContinuityLab's *problem statement*, so it is covered in more depth. All items below were verified by retrieving their listing/documentation pages unless marked otherwise.

**Dedicated save-compatibility tools (all stop at save-data validation; none executes gameplay continuation):**

1. **SaveCompat** (KanadeK) — see §3.1. MIT, JSON saves, migration-chain CI, preservation rules, semantic diffs. No gameplay execution documented.
2. **Save Compatibility Tester — Save Migration & Regression Testing** (publisher Kordzor; Unity Asset Store; <https://assetstore.unity.com/packages/tools/utilities/save-compatibility-tester-save-migration-regression-testing-402638>) — $19.99, version 1.0, released Oct 6 2026, Unity 6000.5.4, 46.7 KB, Standard Unity Asset Store EULA; the listing carries a "Created with AI" disclosure label and had no ratings at retrieval. Listing description (retrieved via search snippet; the description block did not render in the direct page fetch): "an Editor tool for detecting save-data regressions before shipping an update. Keep anonymized save files from previous releases as fixtures, connect your real save loader through a lightweight adapter, and test every historical save from one window. The tool reports whether each save passed, produced a warning, or failed." Keywords include save migration, regression testing, CI/CD. *This is conceptually the closest commercial analogue to ContinuityLab's fixture-corpus idea inside the Unity editor — but it tests the save loader/migration code, not gameplay.*
3. **Save Compatibility Lab** (Kevin Bjorvand / Bjorvand Solutions; Unity Asset Store; <https://assetstore.unity.com/packages/tools/utilities/save-compatibility-lab-402202>; documentation at <https://bjorv.com/assets/save-compatibility-lab/docs/> — documentation page retrieved) — $69.99, verified working in Unity 2022 and Unity 6 (compatibility table shows 6000.3.9f1). "Reads your save format out of your code … walks the whole graph under Unity's own serialization rules"; capture a snapshot at release, then "every change to the shape of your saves is reported against it: fields removed, renamed, retyped, or moved; enum members renumbered; [SerializeReference] types renamed"; batch mode and CI; findings reference; documented limitations section. Its framing ("The save loaded perfectly and came back wrong") mirrors ContinuityLab's motivation, but the checks are over serialised *data shape*, not gameplay behaviour.
4. **Godot Save Shape Check** (publisher Karrden; Godot Asset Store; <https://store.godotengine.org/asset/karrden/godot-save-shape-check/> — page retrieved) — **MIT**, editor plugin plus dependency-free Python CLI and GitHub Action; compares representative JSON saves from released builds with the current save shape; removed fields/changed value types/changed array item types are errors, new fields are warnings. Crucially, its own description states the boundary ContinuityLab occupies: "It does not run migration code, inspect encrypted or binary saves, compare every runtime value, **or prove that gameplay still works**." An optional paid "migration kit" is offered at karrden.itch.io. The listing carries a "This Item Uses AI" label; independent community tool, not affiliated with the Godot Foundation.
5. **FreeCiv `savecompat.c`** — see §3.1: in-engine migration practice (GPL-2.0), not a testing tool.

**Engine-native versioning mechanisms (migration mechanics, not testing tools):**

- **Unreal Engine:** `ULocalPlayerSaveGame.SavedDataVersion` — "The value of GetLatestDataVersion when this was last saved. Subclasses can override GetLatestDataVersion and then handle fixups in HandlePostLoad" (verified via Epic Games documentation, UE 5.4). `FCustomVersion` / `FArchive::UsingCustomVersion` provide GUID-keyed custom versioning for serialisation (verified via Epic documentation, UE 5.8/5.2). Official overview: "Versioning of Assets and Packages in Unreal Engine" (verified via Epic documentation snippet). These are mechanisms studios use to *implement* migration; none of them *tests* that migrated saves continue correctly.
- **Godot:** no official engine-level save-versioning/testing facility was found in the documentation; community patterns (version field + incremental migration functions on load) are widely documented in third-party skill/reference material (e.g. godot-master skill references, via search snippets) — practice, not tooling.

**Community evidence of the problem (verified via forum snippets):**

- VCMI forum thread "Savegame format suggestion" (2014, <https://forum.vcmi.eu/t/savegame-format-suggestion/927>): current save format "like to break after every major vcmi update"; discussion of why serialise-as-is formats make old-save compatibility hard.
- FreeCiv redmine savecompat patches and commit messages (e.g. mandatory-field fixes to prevent "savegame loading failure").

**Assessment:** The save-compatibility *tool* niche is real, active (multiple 2026 releases) and converging on ContinuityLab's motivation ("the save loaded fine, but is the game still playable?"). However, every dedicated tool I verified stops at save-data validation — structure, schema, shape, preservation, migration-chain correctness. The strongest evidence for the gap is that Godot Save Shape Check's own description explicitly disclaims proving "gameplay still works", and Save Compatibility Tester/Lab describe loader/shape testing without any gameplay execution. I found **no** public tool that loads historical saves into two game versions, executes semantic gameplay actions in both, and compares behaviour against declarative contracts. Caveat: asset stores and patent offices are large; this is not an exhaustive sweep (§7).

---

## 5. Comparison table

Legend: ✓ = verified present; ✗ = verified absent / not documented; ~ = partial or adjacent. "Runs gameplay" means executing the actual game (not merely analysing traces or save data).

| Project / approach | Type | License | Save fixtures | Runs gameplay | Cross-version compare | Behavioural contracts (declarative) | Failure minimisation | Maturity signal |
|---|---|---|---|---|---|---|---|---|
| SaveCompat (KanadeK) | Save-migration CI (JSON) | MIT | ✓ | ✗ | ✓ (migration chain) | ~ (preservation rules, data-level) | ✗ | Active; releases, CI |
| Desync Doctor (KanadeK) | Trace-divergence diagnostic | MIT | ✗ | ✗ (analyses traces; probes JS adapters) | ✗ (peers/ambient profiles) | ✗ | ✓ (bounded dd) | Active; CI, viewer |
| Godot Demo Recorder (jfmherokiller) | Input record/replay addon | MIT | ✗ | ✓ (replays recorded input) | ✗ | ✗ (state-watch checksums) | ✗ | Early (0 stars) |
| Demo Recorder (ro-nan) | Session recorder | none stated | ✗ | ✗ (records/playback) | ✗ | ✗ | ✗ | Early; no license |
| playcal | Input replay + mark comparison | none stated (PyPI) | ✗ | ✓ (replays input) | ✗ | ~ (marks in code) | ✗ | Early |
| Quest'n'Click | Adventure engine + solver | MIT | ✗ | ✓ (solver plays engine) | ✗ (single version) | ~ (dead-end detection) | ✗ | Active; 4160 test declarations |
| Save Compatibility Tester (Kordzor) | Unity editor save-regression tool | Commercial EULA | ✓ | ✗ | ✓ (historical saves vs current loader) | ~ (pass/warn/fail) | ✗ | v1.0, Oct 2026; AI-assisted label |
| Save Compatibility Lab (Bjorvand) | Unity editor save-shape/migration tool | Commercial | ✓ (corpus + snapshots) | ✗ | ✓ (shape vs release snapshot) | ~ (shape findings) | ✗ | v1.0.0, docs Aug 2026 |
| Godot Save Shape Check (Karrden) | Godot editor save-shape check | MIT | ✓ (representative) | ✗ | ✓ (shape) | ✗ (errors/warnings only) | ✗ | Community; CLI + Action |
| FreeCiv savecompat.c | In-engine migration layer | GPL-2.0 | n/a | n/a | ✓ (loads old saves) | n/a | n/a | Mature practice (1996–) |
| Unreal versioning (SavedDataVersion / FCustomVersion) | Engine-native mechanism | Proprietary | n/a | n/a | ✓ (fixups on load) | n/a | n/a | Mature (engine docs) |
| Hypothesis stateful testing | PBT framework | MPL-2.0 | ✗ | ~ (in-process system) | ✗ | ~ (invariants as code) | ✓ (shrinks sequences) | Mature |
| quickcheck-state-machine | PBT library | BSD-3-Clause | ✗ | ~ (in-process monadic code) | ✗ | ~ (pre/postconditions as code) | ✗ | Mature |
| Delta debugging (ddmin/HDD/C-Reduce) | Test-case reduction techniques | Papers/tools (various) | ✗ | ✗ | ✗ | ✗ | ✓ (core purpose) | Established (2000–) |
| MBT for games (Prasetya ICSTW 2025) | Research approach | Paper | ✗ | ✓ (agents play game) | ✗ | ~ (model predicates) | ✗ | Research |
| Cross-version game regression (SAGE, diff-Qlearning, CN122045036A, CN115510454A) | Research / patents | Paper / patents | ✗ | ✓ | ✓ | ✗ (bug signals, multimodal diff) | ✗ | Research / pending patents |
| **ContinuityLab (this project)** | Cross-version gameplay compatibility laboratory | MIT (per LICENSE) | ✓ (immutable Save Museum) | ✓ (both versions via adapter) | ✓ (baseline vs candidate) | ✓ (declarative, waivers, no code execution) | ✓ (dd-style, fresh-run validated) | Pre-release |

---

## 6. ContinuityLab's specific contribution

**Honest positioning.** Every individual ingredient of ContinuityLab has verified prior art:

- Historical-save corpora tested through migration chains: SaveCompat, Save Compatibility Tester, Save Compatibility Lab, Godot Save Shape Check (§3.1, §4.5).
- Deterministic input/state recording, replay and first-divergence detection: Godot Demo Recorder, playcal, Desync Doctor (§3.2, §3.3).
- Stateful action-sequence generation with invariant checking and failure shrinking: Hypothesis stateful testing, quickcheck-state-machine (§4.3).
- Failure minimisation: delta debugging / ddmin and successors (§4.4).
- Cross-version behavioural comparison for games: differential-testing literature, SAGE/diff-Qlearning, ICSME 2020 MMORPG regression work, and at least two Chinese patents (§4.1, §4.5).

**What appears unaddressed in the combination I verified.** Within the scope of the searches recorded in §2, I found **no single public tool or documented practice that combines all of the following**:

1. immutable historical save fixtures (a "Save Museum") as the input corpus;
2. actual execution of *both* a baseline and a candidate game version, each loading/migrating the same fixture;
3. execution of *equivalent semantic gameplay actions* (not raw input replay, not save-data inspection) in both versions;
4. comparison of structured observations against *declarative behavioural contracts* — data files with no executable code — including explicit *waivers* that classify intentional gameplay changes as non-regressions;
5. first-meaningful-divergence detection plus delta-debugging-style *minimisation of failing action sequences*, each candidate validated in a fresh isolated run;
6. reproducible regression-evidence export and a CI release gate;
7. an engine-agnostic adapter protocol (with a Godot 4 reference adapter) and local-first operation.

The closest partial combinations are: (a) KanadeK's SaveCompat + Desync Doctor portfolio, which covers save-migration validation and trace-divergence diagnosis/minimisation but never executes gameplay continuation and has no contract/waiver model; (b) the Unity/Godot save-compatibility tools, which explicitly stop at save-data validation (Godot Save Shape Check's description disclaims proving "gameplay still works"); (c) the research line (SAGE, diff-Qlearning, MMORPG regression testing), which compares cross-version behaviour but via RL/LLM exploration rather than declarative contracts, and is not save-fixture centric; (d) patent CN122045036A, which covers dual-version launch-and-compare but at the presentation-signal level.

**Stated with appropriate hedging.** This is an absence-of-evidence claim bounded by my searches (web search, SearXNG, GitHub API, two public asset stores, targeted academic/patent lookups on 2026-12-10). I cannot prove that no such tool exists — including inside studios, private repositories, or engines' internal QA pipelines. What I can say with evidence: the problem ("saves load but gameplay breaks") is explicitly recognised by multiple independent 2026 tool descriptions and by the academic literature, and the verified tools deliberately stop short of behavioural continuation testing. That is a real, documented gap that ContinuityLab's combination addresses — not a claim of global novelty.

---

## 7. Gaps and risks

Things a reviewer should check, and factors that could make parts of ContinuityLab redundant:

1. **The KanadeK portfolio is the nearest prior art and is active.** SaveCompat and Desync Doctor (same author, both MIT, both with CI/release discipline and their own prior-art scans — Desync Doctor's `COMPETITOR_SCAN.md` dated 2026-07-28) already occupy the save-migration-CI and divergence-minimisation niches. If that author extends into "run the game and check behaviour", ContinuityLab's differentiation narrows to the contract/waiver model and the save-fixture museum. Reviewers should watch both repositories.
2. **Commercial asset-store tools could close the gap.** Save Compatibility Tester, Save Compatibility Lab and Godot Save Shape Check are recent (2026), commercially motivated, and already use ContinuityLab-style framing ("the save loaded perfectly and came back wrong"). Godot Save Shape Check offers a paid "migration kit". None currently runs gameplay, but the boundary is a product decision away from being crossed.
3. **Research tools may be adapted.** SAGE (accepted at Automated Software Engineering journal), diff-Qlearning, and the MMORPG regression-testing line (ICSME 2020) show growing academic interest in cross-version game regression. These are exploration-focused and not contract-driven, but an adapted research prototype could overlap.
4. **Redundancy risk within existing pipelines.** A studio that already runs (a) save-migration CI in the SaveCompat/Kordzor/Bjorvand style, (b) deterministic replay testing (Godot Demo Recorder / playcal style), and (c) manual QA may regard ContinuityLab's added value as modest. ContinuityLab's defensible value concentrates in the *behavioural contract + waiver* layer and reproducible evidence; if that layer proves weak in practice, the tool reduces to a combination of existing parts.
5. **Adapter integration cost is the real adoption barrier.** The charter lists "automatic understanding of arbitrary games without integration work" as a non-goal. Every competitor that avoids integration (save-shape checkers) is shallower; every deeper approach (MBT, RL exploration) pays a modelling/training cost. ContinuityLab sits between them, but the adapter protocol's ease of use is unproven outside the bundled demo game.
6. **Patent exposure.** CN122045036A (filed 2025-12-30, pending) claims a cross-version game regression method: simultaneous old/new launch with same seed/script, frame-synchronised collection, difference computation, anomaly localisation and playback. ContinuityLab's semantic-contract, save-fixture approach differs materially (presentation-signal vs semantic-state comparison; no seed-synchronisation requirement documented), but a formal patent-landscape review is advisable before any filing or commercialisation. US5754860 (compiler differential testing, granted 1998) is old enough that its claims have likely expired, but I did not perform legal analysis. CN115510454A (NetEase) covers replaying recorded real-player control data against target versions.
7. **Determinism assumptions.** Desync Doctor and the Godot recorder assume (or detect) deterministic simulation. ContinuityLab's exploration must handle non-determinism honestly — the charter's determinism invariant ("non-reproducible outcomes are reported as such, never hidden") is the right stance, but reviewers should verify the implementation matches it, since flaky games would undermine every comparison claim.
8. **Name-collision and discoverability noise.** "SaveCompat" also denotes FreeCiv internals; "Desync Doctor" is easily confused with cheat-product documentation ("Desync Docs"); "Godot Demo Recorder" matches two unrelated repositories; "Quest'n'Click" had a repository transfer (wanoo → Quest-n-Click org). Positioning and SEO should account for this.
9. **License verification depth.** Licenses were verified via README badges, GitHub API metadata and package pages (MIT for SaveCompat/Desync Doctor/Quest'n'Click/Godot Save Shape Check/jfmherokiller recorder; GPL-2.0 for FreeCiv; MPL-2.0 for Hypothesis; BSD-3-Clause for quickcheck-state-machine; none stated for ro-nan recorder and playcal). I did not audit full license texts or copyright chains.
10. **Unverified items carried in this document:** the diff-Qlearning original citation (SAGE ref [44]); jfmherokiller's Godot Asset Store listing; Save Compatibility Tester's full listing description (search snippet only); star counts are point-in-time signals from 2026-12-10 searches.

---

## 8. References (URLs inspected)

**Named projects**
- <https://github.com/KanadeK/savecompat> (repo page; raw README retrieved: <https://raw.githubusercontent.com/KanadeK/savecompat/main/README.md>)
- <https://kanadek.github.io/savecompat/> (live example report, via search result)
- <https://github.com/KanadeK/desync-doctor> (repo page; raw README retrieved: <https://raw.githubusercontent.com/KanadeK/desync-doctor/main/README.md>)
- <https://raw.githubusercontent.com/KanadeK/desync-doctor/main/docs/COMPETITOR_SCAN.md>
- <https://kanadek.github.io/desync-doctor/> (via search result)
- <https://desync-4.gitbook.io/desync-docs/russkii/english/desync-system-checker/comparing-before-and-after-data> (via search snippet — cheat-product docs, name collision)
- <https://github.com/jfmherokiller/godot-demo-recorder> (README + metadata via GitHub API)
- <https://github.com/ro-nan/godot-demo-recorder> (README + metadata via GitHub API)
- <https://github.com/Quest-n-Click/quest-n-click> (README + metadata via GitHub API; `wanoo/quest-n-click` resolves to same repo)
- <https://github.com/Quest-n-Click/quest-n-click/wiki/EN-Start-What-It-Is> (via search snippet)
- <https://pypi.org/project/playcal/> (PyPI JSON API; 0.2.0 page snippet via search result)

**Save-compatibility tools and practices**
- <https://assetstore.unity.com/packages/tools/utilities/save-compatibility-tester-save-migration-regression-testing-402638> (page fetched; description via search snippet)
- <https://assetstore.unity.com/packages/tools/utilities/save-compatibility-lab-402202> (via search snippet)
- <https://bjorv.com/assets/save-compatibility-lab/docs/> (documentation page fetched)
- <https://store.godotengine.org/asset/karrden/godot-save-shape-check/> (page fetched)
- <https://github.com/freeciv/freeciv> (GitHub API; `server/savegame/savecompat.c` raw file header retrieved)
- <https://sources.debian.org/src/freeciv/2.6.3-1/server/savecompat.c/> (via search result)
- <https://redmine.freeciv.org/attachments/1994> (via search result)
- <https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ULocalPlayerSaveGame/SavedDataVersion> (UE 5.4 docs)
- <https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/Serialization/FCustomVersion> (UE 5.2/5.8 docs)
- <https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/FArchive/UsingCustomVersion> (UE 5.8 docs)
- <https://dev.epicgames.com/documentation/unreal-engine/versioning-of-assets-and-packages-in-unreal-engine> (via search snippet)
- <https://forum.vcmi.eu/t/savegame-format-suggestion/927> (via search snippet)
- <https://docs.godotengine.org/en/stable/tutorials/animation/creating_movies.html> (Godot movie-maker docs)

**Differential testing**
- <https://dblp.org/rec/journals/dtj/McKeeman98.html> (McKeeman 1998)
- <https://patents.google.com/patent/US5754860> and <https://patentimages.storage.googleapis.com/bd/fb/7e/1d83ed85666dcf/US5754860.pdf>
- <https://dl.acm.org/doi/fullHtml/10.1145/3551349.3560503> and <https://acm-stag.literatumonline.com/doi/10.1145/3551349.3560503> (Castellano et al., ASE 2022)
- <https://researchmap.jp/f-ishikawa/published_papers/49695476> (Multi-Agent Differential Testing for the Game of Go, FaSE4Games 2025)
- <https://arxiv.org/abs/2512.00560> and <https://ar5iv.labs.arxiv.org/html/2512.00560> / <https://arxiv.org/html/2512.00560v2> (SAGE)
- <https://eureka.patsnap.com/patent/CN122045036A> (cross-version game regression patent)
- <https://patentimages.storage.googleapis.com/ac/76/03/2442426bcb1e29/CN115510454A.pdf> (NetEase game-testing patent, first page)
- <https://mlsec.de/docs/2024b-asiaccs.pdf> (differential-testing history, via search snippet)

**Model-based testing**
- <https://onlinelibrary.wiley.com/doi/10.1002/stvr.456> (Utting/Pretschner/Legeard taxonomy) and <https://qa-eprints.qut.edu.au/57853/1/master_pdflatex.pdf>
- <https://ieeexplore.ieee.org/abstract/document/10962518> (Prasetya, ICSTW 2025); <https://www.scopus.com/pages/publications/105004739008>; <https://www.semanticscholar.org/paper/3ca701dc4b2befb067f28682ade0c401eb821f89>
- <https://ieeexplore.ieee.org/abstract/document/11712397> (AI-driven automated game testing survey, via search snippet)

**Stateful property-based testing**
- <https://hypothesis.readthedocs.io/en/latest/stateful.html> (v6.170.38 docs fetched)
- <https://sources.debian.org/src/python-hypothesis/5.43.3-1/debian/copyright/> (MPL-2.0 evidence)
- <https://hackage.haskell.org/package/quickcheck-state-machine> (BSD-3-Clause, 0.10.4)
- <https://www.stackage.org/lts-20.23/package/quickcheck-state-machine-0.7.2> (via search snippet)

**Delta debugging**
- <https://dl.acm.org/doi/abs/10.1145/347324.348938> (Hildebrandt & Zeller, ISSTA 2000)
- <https://acm-stag.literatumonline.com/doi/10.1109/32.988498> (Zeller & Hildebrandt, IEEE TSE 2002)
- <https://store.computer.org/csdl/journal/ts/2025-03-10859156/23X97jMgYjm> (2025 retrospective)
- <https://dl.acm.org/doi/pdf/10.1145/3705305> (citation record for HDD) and <https://ieeexplore.ieee.org/abstract/document/9463050/references> (Misherghi & Su, ICSE 2006)
- <https://export.arxiv.org/pdf/2104.03637> (Extending Hierarchical Delta Debugging with Hoisting)
- <https://blog.regehr.org/archives/1678> (C-Reduce)
- <https://dlnext.acm.org/doi/fullHtml/10.1145/3363562> (Survey of Compiler Testing — cause reduction)

**Game regression testing (related)**
- <https://www.computer.org/csdl/proceedings-article/icsme/2020/561900a692/1oqKNobL9i8> and <https://xplorestaging.ieee.org/document/9240641> (Wu et al., "Regression Testing of MMORPGs", ICSME 2020)
- <https://dl.acm.org/doi/abs/10.1109/GAS66647.2025.00006> (Mioto & Petrillo, recording-based game test automation mapping, GAS 2025)
- <https://dl.acm.org/doi/abs/10.1016/j.infsof.2025.107679> (metamorphic testing of chess engines, replication study, IST 2025 — adjacent game-software testing concept)
- <https://pypi.org/project/gdmutant/> (GDScript mutation testing — adjacent Godot test-quality tooling, via search snippet)

*Search tooling used: built-in `web_search`; local SearXNG at `http://127.0.0.1:8888` (queries: `"SaveCompat" save compatibility`, `"Desync Doctor"`, `Desync Doctor diagnosis`, `Godot demo recorder addon`, `godot asset library demo recorder`); GitHub REST API search/repositories/readme endpoints; direct page fetches as listed above.*
