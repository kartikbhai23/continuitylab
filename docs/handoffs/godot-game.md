# Handoff record: godot-game (Godot gameplay engineer)

**Owner:** godot-game
**Updated:** 2026-12-10T13:50+05:30
**Status:** in progress — M1 COMPLETE, starting M2

## Current objective

Shared task `task-1` (claimed, revision 2): build the Echoes of Outpost 7 demonstration
game + cl_protocol:1 reference adapter under `game/`, three version snapshots
(1.0 baseline / 1.1 regressed / 1.2 fixed), materialisation + fixture-capture scripts,
and e2e tests against the real engine's `ProcessAdapter`.
**M1 (stdin/stdout verification) is COMPLETE — working approach recorded below.**
Next: M2 (game project), then M3–M6.

## Completed work

- [x] Read AGENTS.md, PROJECT_CHARTER.md, ARCHITECTURE.md, docs/ADAPTER_PROTOCOL.md,
  docs/BEHAVIOUR_CONTRACTS.md, DEVELOPMENT_STATUS.md, engine adapter code
  (`src/continuitylab/adapters/{protocol,process,base}.py`, `core/session.py`,
  `core/models.py`, `config.py`).
- [x] Claimed `task-1` via team board (owner: godot-game, status in_progress).
- [x] **M1 — empirical stdin/stdout verification COMPLETE.** Full evidence + working
  recipe recorded in "M1 results" below. Probe project was at `game/probe/`
  (deleted after M1; recipe below is sufficient to reproduce).

## M1 results — WORKING stdin/stdout approach (VERIFIED)

Godot binary: `4.7.2.stable.official.ed1daf0bf` at `<private-home>/AI/tools/godot-4.7.2/godot`.

### What works (verified empirically)

1. **Reading stdin: `OS.read_string_from_stdin()`** — this build has native OS stdin
   methods: `read_string_from_stdin`, `read_buffer_from_stdin`, `get_stdin_type`,
   `get_stdout_type`, `get_stderr_type`. Semantics (verified):
   - **Line-based and blocking**: returns one line per call (without trailing `\n`),
     blocks until a line arrives, streams correctly while the pipe stays open
     (verified: 3 sequential requests each answered within ~50 ms while stdin open).
   - Returns `""` on EOF (stdin closed) — use as the exit signal.
2. **Writing stdout: `print(json_line)`** — goes to stdout, **flushed immediately**
   even when stdout is a pipe (verified: responses arrived at the driver within
   ~50 ms, not batched at exit).
3. **`--no-header` flag**: suppresses the startup version banner on stdout while
   KEEPING print() output. Essential for a clean NDJSON stdout.
4. **`--quiet` must NOT be used**: it silences stdout messages (i.e. print()) —
   verified: with `--quiet`, print() output disappeared entirely.
5. **User args**: `godot ... -- --adapter` → `OS.get_cmdline_user_args()` returns
   `["--adapter"]` (verified). Env vars also work (`OS.get_environment`).
6. **`XDG_DATA_HOME=<writable dir>`**: redirects Godot's user-data dir
   (`~/.local/share/godot/app_userdata/<project>`) into the workspace; eliminates
   stderr error spam about unwritable user dir (verified). The bash sandbox here
   cannot write `~/.local/share`, so launches MUST set XDG_DATA_HOME (engine
   `launch.env` supports it; ProcessAdapter merges env).
7. **Shutdown**: on `terminate` → write response → exit read loop → `quit()` →
   process exits code 0 in ~60 ms (verified). On stdin EOF → same clean exit (verified).

### What does NOT work (verified failures — do not use)

- `FileAccess.open("stdio", FileAccess.READ)` → fails (err=7). `"stdio://"` → fails.
- `FileAccess.open("stdio", FileAccess.WRITE)` → opens "OK" but writes go NOWHERE
  (verified: stored lines never appear on stdout/pipe/file). Do not use for output.
- `FileAccess.open("/dev/stdin"|"/dev/fd/0"|"/dev/stdout", ...)` → all fail (err=12).
- `pipe://` scheme → fails (err=22, "Pipe name is already used by file").
- **Threads for reading**: a reader Thread blocked in `read_string_from_stdin()`
  prevents clean process exit — `wait_to_finish()` hangs; abandoning it produces
  "Thread object destroyed without completion" warning and the process did not exit
  within 8 s (verified with probe5/probe6). **Use the no-thread blocking-read design.**
- `ClassDB.class_get_method_info` / `class_has_method` do not exist in this build
  (parse errors) — use `ClassDB.class_get_method_list` only.
- GDScript: `String.strip()` does NOT exist — use `String.strip_edges()`.

### Exact working command line (adapter mode)

```
XDG_DATA_HOME=<writable-dir> <private-home>/AI/tools/godot-4.7.2/godot \
  --headless --no-header --path <project_dir> -- --adapter
```

(`--` separates engine args from user args; adapter mode selected via
`OS.get_cmdline_user_args()` containing `--adapter`, or env `CL_ADAPTER=1`.)

### Working code pattern (verified, probe7.gd — no-thread blocking read loop)

```gdscript
extends SceneTree   # or a Node in the main scene for the real game

var _running := true

func _initialize():            # real game: run from _ready() of an adapter Node
    while _running:
        var line := OS.read_string_from_stdin()   # blocks; one line per call; "" on EOF
        if line.strip_edges() == "":
            break                                 # EOF -> exit
        _handle(line)
    quit()                  # real game: get_tree().quit()

func _handle(line: String):
    var req = JSON.parse_string(line)
    # ... dispatch on req.method; respond with:
    # print(JSON.stringify({"cl_protocol": 1, "type": "response", "id": rid,
    #                       "ok": true, "result": {...}}))
    # on method == "terminate": respond, then _running = false
```

### Probe evidence (abridged)

- driver3.py (thread variant): hello/observe/terminate all answered <0.3 s; but
  terminate path hung at exit (thread blocked in read) → led to no-thread design.
- driver4.py + probe7.gd (no-thread): terminate → EXIT CODE 0 in 0.06 s;
  EOF → EXIT CODE 0. Clean stdout with `--no-header`.
- XDG test: `XDG_DATA_HOME=.../.xdg godot --headless --no-header --path . --script
  res://micro_print.gd` → stdout = `MICRO_PRINT_LINE` only; stderr empty;
  `.xdg/godot/app_userdata/cl-probe` created.

## Modified files

- `docs/handoffs/godot-game.md` — this record.
- `game/probe/` — M1 probe project (probe.gd, probe2–7.gd, micro_*.gd, driver*.py);
  **deleted after M1** (recipe above preserves everything needed).

## Technical decisions

- Versions are **directory snapshots** under `game/history/v1.0/` and `game/history/v1.1/`
  (not git tags): the game lives inside the monorepo; the lead integrates/commits;
  self-contained directories are directly materialisable and diffable. `game/` itself
  is v1.2. (Per task brief.)
- Demo project config at `examples/demo-project/continuitylab.json` (lead's handoff
  shows no conflict; lead works in `src/continuitylab/api/`).
- Adapter mode selection: `--adapter` user arg (primary) or `CL_ADAPTER=1` env
  (fallback). Engine `LaunchSpec.env` is merged into process env by ProcessAdapter.
- No-thread blocking-read adapter loop (rationale above: threads block clean exit;
  engine requests are synchronous so blocking is safe).
- Planned save-schema evolution (documented here before implementation):
  - Schema 1 (v1.0): base observation-shaped state.
  - Schema 2 (v1.1): renames `inventory.items.*.tags`→`keywords`,
    `world.current_region`→`world.current`, adds `meta`. **v1.1 migration 1→2 drops
    `npc.dialogue.ren.flags` (REGRESSION #2).**
  - Schema 3 (v1.2): v1.2's 1→2 migration carries flags→`dialogue_flags` (FIX),
    2→3 renames back to `tags`/`current_region`/`flags` (FIX) — flags survive.
  - Observation shape is ALWAYS the canonical §6 shape (tags/flags/current_region)
    regardless of save schema; save format is an internal detail.
- No randomness at all in the game (fixed yields) → `load_save` accepts `params.seed`
  but state is seed-independent (documented in adapter + handoff).

## Test results

```
M1 probes (game/probe/, since deleted):
  driver3.py: hello/observe/terminate round-trips <0.3s via thread design (exit hang found)
  driver4.py + probe7.gd: terminate EXIT=0 (0.06s), EOF EXIT=0 — no-thread design VERIFIED
  XDG_DATA_HOME test: clean stdout, clean stderr, userdata redirected — VERIFIED
```

## Unresolved issues

- None blocking. M2 implementation decisions recorded under Technical decisions.

## Exact next steps

1. M2: create `game/` project: project.godot (gl_compatibility, autoloads GameState +
   SaveSystem, main scene main.tscn), version.gd (1.2.0 / schema 3), services,
   UI scene, RELEASNOTES.md.
2. M3: adapter loop (no-thread pattern above) + hello profile + all protocol methods;
   verify via a Python driver mimicking ProcessAdapter.
3. M4: snapshot v1.0 (schema 1) + v1.1 (schema 2, 2 regressions) under game/history/;
   scripts/materialise_versions.sh.
4. M5: scripts/capture_fixtures.py → examples/demo-project/fixtures/ + sha256s.
5. M6: tests/e2e/test_godot_adapter.py (ProcessAdapter conformance + regression
   scenario + migration test); run with .venv pytest; record output.
6. Update this handoff after each milestone; final message to lead.

## Verified vs unfinished

**Verified:** M1 stdin/stdout approach (exact recipe + code pattern above, with probe
evidence); Godot 4.7.2 binary; engine protocol surface understood.
**Unfinished:** M2–M6 (game project, adapter, versions, fixtures, e2e tests).