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
2. **Bounded tasks with acceptance criteria.** Every delegated task states: objective,
   files owned (no overlapping write scopes), acceptance criteria, required evidence
   (test output, logs, screenshots).
3. **One writer per file.** Concurrent edits to the same file are forbidden; integration
   is the orchestrator's job.
4. **Verify before claiming.** No fabricated test results, screenshots or progress.
   Every claim links to executable evidence.
5. **Single inference slot.** The development environment supports one active inference
   slot; subagent work is coordinated (at most a small number of concurrent agents,
   sequenced where they share resources), not maximally parallel.
6. **GPU coordination.** GPU-heavy tools (Blender renders, ComfyUI, audio/video models)
   run only through the managed resource-coordination workflow; never compete with
   Godot test runs.
7. **Scope discipline.** Work only inside the project directory and approved temporary
   locations. Never modify launcher, Basalt/DSH configuration, ComfyUI configuration,
   GPU handover infrastructure or unrelated user projects.
8. **No publication.** Nothing is published externally (git push, releases, packages)
   without explicit owner approval.
9. **Commits at verified milestones.** Local git commits after each verified increment,
   with messages describing what was verified.
10. **Honesty about completeness.** Incomplete exploration, partial tests and uncertain
    results are reported as such, everywhere.

## Definition of done (per component)

- Implementation + strict validation at boundaries.
- Unit tests covering invariants and failure modes.
- Integration evidence where the component crosses a boundary.
- Documentation updated (architecture, contracts, limitations as relevant).
- `DEVELOPMENT_STATUS.md` updated with what is verified vs pending.