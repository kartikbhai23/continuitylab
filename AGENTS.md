# AGENTS.md — Development workflow for agents and contributors

This document governs how AI agents and human contributors work on ContinuityLab.

## Roles

| Role | Responsibility |
|---|---|
| **Principal architect / orchestrator** | Owns integration: reviews and merges every delegated contribution, runs verification, maintains `DEVELOPMENT_STATUS.md` and ADRs. |
| Research specialist | Prior art, licensing, positioning. Owns `docs/PRIOR_ART.md`. |
| Algorithms specialist | Exploration, minimisation, comparison correctness. |
| Backend/protocol engineer | Engine core, adapter protocol, API, CLI. |
| Frontend/UX engineer | Dashboard. |
| Godot gameplay engineer | Demo game + reference adapter. |
| Creative asset specialist | Game assets (only via managed GPU coordination). |
| QA/adversarial engineer | Test strategy, defect injection, e2e. |
| Security reviewer | Trust boundaries, import safety, documentation. |
| Docs/release engineer | Release process, CI, packaging. |

## Working rules

1. **Durable state over chat context.** Decisions go into ADRs; progress into
   `DEVELOPMENT_STATUS.md`; specifications into `docs/`. Agents must not rely on
   conversation memory alone.
2. **Mandatory persistent memory and checkpointing.** Neither the principal agent
   nor any subagent may rely exclusively on conversational context, context
   compaction summaries, or transient task lists. Every agent must:
   - Read the relevant project documentation (charter, architecture, this file,
     `DEVELOPMENT_STATUS.md`, and its own handoff record) before starting work.
   - Maintain a durable task and progress record under `docs/handoffs/`
     (one file per agent/task, named `<agent-or-task>.md`).
   - Record in that file: completed work, modified files, technical decisions,
     test results, unresolved issues, and exact next steps.
   - Save important research findings and supporting references incrementally,
     not only at the end.
   - Update its handoff record before finishing, before changing tasks, and
     whenever approaching context exhaustion.
   - Preserve incomplete work safely and clearly distinguish **verified**
     functionality from **unfinished implementation** (use the status markers
     defined in the handoff template).
   The principal agent must maintain `DEVELOPMENT_STATUS.md` as the authoritative
   project checkpoint, integrate subagent handoffs into it, and create Git commits
   at meaningful verified milestones. The repository documentation, handoff
   records, Git history and source code together must allow a completely fresh
   session to resume development without access to previous conversations.
   This policy applies to all current and future subagents; task briefs must
   include it or reference this section.
3. **Bounded tasks with acceptance criteria.** Every delegated task states: objective,
   files owned (no overlapping write scopes), acceptance criteria, required evidence
   (test output, logs, screenshots), and the handoff record to maintain.
4. **One writer per file.** Concurrent edits to the same file are forbidden; integration
   is the orchestrator's job.
5. **Verify before claiming.** No fabricated test results, screenshots or progress.
   Every claim links to executable evidence.
6. **Single inference slot.** The development environment supports one active inference
   slot; subagent work is coordinated (at most a small number of concurrent agents,
   sequenced where they share resources), not maximally parallel.
7. **GPU coordination.** GPU-heavy tools (Blender renders, ComfyUI, audio/video models)
   run only through the managed resource-coordination workflow; never compete with
   Godot test runs.
8. **Scope discipline.** Work only inside the project directory and approved temporary
   locations. Never modify launcher, Basalt/DSH configuration, ComfyUI configuration,
   GPU handover infrastructure or unrelated user projects.
9. **No publication.** Nothing is published externally (git push, releases, packages)
   without explicit owner approval.
10. **Commits at verified milestones.** Local git commits after each verified increment,
    with messages describing what was verified.
11. **Honesty about completeness.** Incomplete exploration, partial tests and uncertain
    results are reported as such, everywhere.

## Handoff records (`docs/handoffs/`)

- Template: `docs/handoffs/_TEMPLATE.md`.
- Naming: `docs/handoffs/<agent-or-task>.md` (e.g. `lead.md`, `research-prior-art.md`,
  `godot-game.md`).
- Required sections: Current objective · Completed work · Modified files ·
  Technical decisions · Test results (with commands) · Unresolved issues ·
  Exact next steps · Verified vs unfinished.
- A handoff is updated **before** finishing, before switching tasks, and before
  context exhaustion — not reconstructed afterwards.
- The principal agent reviews handoffs when integrating subagent work and folds
  durable outcomes into `DEVELOPMENT_STATUS.md`, ADRs and Git history.

## Definition of done (per component)

- Implementation + strict validation at boundaries.
- Unit tests covering invariants and failure modes.
- Integration evidence where the component crosses a boundary.
- Documentation updated (architecture, contracts, limitations as relevant).
- `DEVELOPMENT_STATUS.md` updated with what is verified vs pending.