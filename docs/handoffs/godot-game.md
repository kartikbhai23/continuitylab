# Handoff record: godot-game (Godot gameplay engineer)

**Owner:** godot-game
**Updated:** 2026-12-10T13:35+05:30
**Status:** in progress

## Current objective

Shared task `task-1` (claimed, revision 2): build the Echoes of Outpost 7 demonstration
game + cl_protocol:1 reference adapter under `game/`, three version snapshots
(1.0 baseline / 1.1 regressed / 1.2 fixed), materialisation + fixture-capture scripts,
and e2e tests against the real engine's `ProcessAdapter`. Currently at **M1**: empirical
verification of stdin/stdout access in headless Godot 4.7.2 before building anything.

## Completed work

- [x] Read AGENTS.md, PROJECT_CHARTER.md, ARCHITECTURE.md, docs/ADAPTER_PROTOCOL.md,
  docs/BEHAVIOUR_CONTRACTS.md, DEVELOPMENT_STATUS.md, engine adapter code
  (`src/continuitylab/adapters/{protocol,process,base}.py`, `core/session.py`,
  `core/models.py`, `config.py`) — evidence: this session.
- [x] Claimed `task-1` via team board (owner: godot-game, status in_progress).
- [ ] M1 stdin/stdout probe — in progress.

## Modified files

- `docs/handoffs/godot-game.md` — this record (created).

## Technical decisions

- Versions are **directory snapshots** under `game/history/v1.0/` and `game/history/v1.1/`
  (not git tags): the game lives inside the monorepo and the lead integrates/commits;
  self-contained directories are directly materialisable and diffable. `game/` itself is
  v1.2. Rationale recorded here per task brief.
- Demo project config will live at `examples/demo-project/continuitylab.json` (lead's
  handoff shows no conflict; lead works in `src/continuitylab/api/`).
- Adapter mode selection: TBD from M1 results (candidate: env var via `launch.env`
  and/or `--` user args; engine `LaunchSpec.env` is merged into the process env by
  `ProcessAdapter.start()`).

## Test results

```
(none yet — M1 in progress)
```

## Unresolved issues

- Godot 4.7.2 GDScript stdin/stdout access is unverified; M1 must establish the working
  approach (FileAccess schemes, /dev/stdin, OS APIs, --script mode, threads, print
  buffering when stdout is a pipe).

## Exact next steps

1. Build probe project at `/tmp/cl-godot-probe/` (fallback `game/probe/`): enumerate
   OS/FileAccess methods, try `FileAccess.open` schemes (`stdio`, `stdio://`,
   `/dev/stdin`), test `print()` flushing with stdout as a pipe, test user args/env.
2. Run interactive round-trip test with a Python driver mimicking ProcessAdapter.
3. Record working command + code pattern in this handoff, then start M2.

## Verified vs unfinished

**Verified:** Godot binary `4.7.2.stable.official.ed1daf0bf` at
`<private-home>/AI/tools/godot-4.7.2/godot`; engine protocol surface read and understood.
**Unfinished:** everything else (M1–M6).