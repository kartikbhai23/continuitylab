# Handoff record: godot-game (Godot gameplay engineer)

**Owner:** godot-game
**Updated:** 2026-12-10T14:20+05:30
**Status:** in progress — M1–M4 COMPLETE, starting M5 (fixture capture)

## Current objective

Shared task `task-1` (claimed, revision 2): build the Echoes of Outpost 7 demonstration
game + cl_protocol:1 reference adapter under `game/`, three version snapshots
(1.0 baseline / 1.1 regressed / 1.2 fixed), materialisation + fixture-capture scripts,
and e2e tests against the real engine's `ProcessAdapter`.
**M1 (stdin/stdout), M2 (game project), M3 (adapter), M4 (versions + materialise)
are COMPLETE and smoke-verified. Next: M5 (fixture capture), then M6 (e2e tests).**

## Completed work

- [x] Read AGENTS.md, PROJECT_CHARTER.md, ARCHITECTURE.md, docs/ADAPTER_PROTOCOL.md,
  docs/BEHAVIOUR_CONTRACTS.md, DEVELOPMENT_STATUS.md, engine adapter code
  (`src/continuitylab/adapters/{protocol,process,base}.py`, `core/session.py`,
  `core/models.py`, `config.py`).
- [x] Claimed `task-1` via team board (owner: godot-game, status in_progress).
- [x] **M1 — empirical stdin/stdout verification COMPLETE.** Full evidence + working
  recipe recorded in "M1 results" below. Probe project was at `game/probe/`
  (deleted after M1; recipe below is sufficient to reproduce).
- [x] **M2 — Godot 4 project at `game/` COMPLETE.** project.godot (gl_compatibility,
  autoloads GameState + SaveSystem, main scene main.tscn), version.gd (1.2.0 / schema 3),
  services/game_state.gd (all semantic state + 10 actions), services/save_system.gd
  (save/load/migrate, schemas 1–3), main.gd + main.tscn (UI mode + adapter mode),
  RELEASNOTES.md. UI-mode smoke: `godot --headless --no-header --path game --quit-after 3`
  → EXIT 0, no script errors.
- [x] **M3 — cl_protocol:1 adapter COMPLETE.** adapter/cl_adapter.gd (pure request→response
  logic) + adapter/canonical_hash.gd (canonical JSON + SHA-256 state_hash); stdio loop in
  main.gd (M1 no-thread pattern). All methods verified via Python driver: hello (profile
  with queries quest_status/has_ability/region_accessible, set_paths abilities.unlocked +
  inventory.items.*.tags, 10-action catalog), health, load_save (seed accepted/ignored,
  state_hash stable across loads), migrate_save, enumerate_actions, observe_state,
  execute_action (game-level failures → ok:false + error + observation:null), save_game
  (returns save_path), terminate (EXIT 0). Full gameplay sequence verified:
  talk_ren(reactor) → explore(lab) → collect_scrap(3) → craft_coil → talk_ren(scrap) →
  explore(reactor_core) → restore_power (unlocks scan) → scan_area → save_game.
- [x] **M4 — three version snapshots + materialise COMPLETE.** game/history/v1.0/
  (schema 1, baseline), game/history/v1.1/ (schema 2, TWO real regressions marked
  `# REGRESSION(v1.1):`), game/ = v1.2 (schema 3, fixes marked `# FIX(v1.2):`).
  scripts/materialise_versions.sh → build/game-v1.0|v1.1|v1.2/ (idempotent; refuses
  overwrite without --force — verified). All three materialised builds smoke-verified:
  v1.0/v1.2 unlock scan on restore_power; v1.1 does NOT (regression #1 is real code).
- [x] **M5 — fixture capture COMPLETE.** scripts/capture_fixtures.py launches the
  materialised v1.0/v1.1 builds via the adapter protocol, runs REAL scripted gameplay,
  and copies saves to examples/demo-project/fixtures/ (+ manifest.json with sha256):
  outpost-v1.0-earlygame/midgame/endgame.save (schema 1), outpost-v1.1-midgame.save
  (schema 2). v1.1 on-disk format made consistent (save_game serialises to the
  restructured schema-2 shape; migration drops flags — the real regression). Migration
  behaviour verified end-to-end (build/verify_migration.py): v1.1 load/migrate of a
  schema-1 save DROPS ren.flags (tags/region restored); v1.2 PRESERVES flags; v1.1
  native schema-2 saves round-trip. See Test results for hashes.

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
- `game/probe/` — M1 probe project; **deleted after M1** (recipe above preserves it).
- `game/project.godot` — gl_compatibility, autoloads GameState + SaveSystem, main scene.
- `game/version.gd` — GAME_ID/GAME_VERSION/PROTOCOL_VERSION/SAVE_SCHEMA_VERSION (v1.2: 1.2.0/3).
- `game/services/game_state.gd` — autoload: canonical state + 10 semantic actions +
  normalize_state_numbers (see Technical decisions).
- `game/services/save_system.gd` — autoload: save_game/load_save_file/migrate_save_file +
  _migrate_step (schema chain; v1.2 carries flags through 1→2→3).
- `game/adapter/cl_adapter.gd` — cl_protocol:1 request handling (pure logic).
- `game/adapter/canonical_hash.gd` — canonical JSON + SHA-256 state_hash.
- `game/main.gd` + `game/main.tscn` — mode selection (adapter vs UI) + UI construction.
- `game/RELEASNOTES.md` — v1.2 in-world notes (compatibility fix).
- `game/history/v1.0/` — full v1.0 snapshot (schema 1; _migrate_step is a no-op).
- `game/history/v1.1/` — full v1.1 snapshot (schema 2; REGRESSION comments in
  game_state.gd + save_system.gd; in-world RELEASNOTES.md that does NOT call them
  regressions).
- `scripts/materialise_versions.sh` — materialises the three snapshots into build/.
- `build/` — generated (gitignored): materialised builds + smoke drivers (.xdg/ holds
  XDG_DATA_HOME for headless runs).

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
- **`class_name` is NOT used** (M2 finding): global class names need a prebuilt class
  cache (`.godot/global_script_class_cache.cfg`), which fresh headless projects lack —
  `Identifier "VersionInfo" not declared` parse errors. All cross-script references use
  `preload()` instead (verified working, including constant access on a preloaded script
  and `.new()`).
- **JSON number parsing (M2 finding):** this Godot build's `JSON.parse_string` returns
  FLOAT for ALL JSON numbers (`{"a": 7}` → 7.0, verified). `GameState.normalize_state_numbers`
  converts integer-valued floats back to int on `load_state` and before writing migrated
  saves, so loaded state matches fresh-state representation (stable state_hash, clean
  save files). Action params are wrapped in `int()`/`String()`/`bool()` at use sites.
- Game progression (deterministic): talk_ren("reactor") → Ren stage 1 + q_reactor stage 1
  + lab accessible + q_comms active; explore(lab) first time → +1 fuel_cell;
  collect_scrap works ONLY at lab/comms_array (2×amount) — elsewhere fails (game-level);
  craft_coil (2 scrap) → override; restore_power at reactor_core (needs coil) → q_reactor
  completed + scan; restore_comms at comms_array (needs active q_comms + fuel_cell) →
  repair; craft_medkit (1 scrap + 1 coil) → q_medbay completed. Energy: explore 5,
  collect 1, craft 2, scan 3, rest restores to max. Ren dialogue stages 0–3 + flags
  (warned_about_reactor, comms_briefed, shared_scrap_cache→+3 scrap one-time,
  medbay_briefed). Region accessibility is derived + monotonic (regions-never-lost).
- UI mode builds Control nodes programmatically (status panel, travel/talk rows with
  OptionButtons, 9-action grid, dialogue box, log) driving the SAME GameState actions —
  one scene (main.tscn), no .tscn fragility across version snapshots.

## Test results

```
M1 probes (game/probe/, since deleted):
  driver3.py: hello/observe/terminate round-trips <0.3s via thread design (exit hang found)
  driver4.py + probe7.gd: terminate EXIT=0 (0.06s), EOF EXIT=0 — no-thread design VERIFIED
  XDG_DATA_HOME test: clean stdout, clean stderr, userdata redirected — VERIFIED

M2/M3 smoke (build/smoke_adapter.py, build/smoke_load.py — temporary drivers):
  UI mode: godot --headless --no-header --path game --quit-after 3 → EXIT 0, no errors
  Adapter: hello/observe/execute×9/save_game/health/enumerate/terminate all OK;
    restore_power unlocks scan (v1.2); game-level failure (repeat restore_power) →
    ok:false + error + observation:null; terminate EXIT 0; stderr clean.
  load_save: migrated=false, state_hash stable across two loads (892e501c…/e99efd6f…);
    migrate_save 3→3 no-op; loaded scrap count int (7) after normalize fix.

M4 version smoke (build/smoke_versions.py):
  v1.0: hello game 1.0.0 schema 1; restore_power → abilities [override, scan] ✓
  v1.1: hello game 1.1.0 schema 2; restore_power → abilities [override] (NO scan) ✓
  v1.2: hello game 1.2.0 schema 3; restore_power → abilities [override, scan] ✓
  materialise_versions.sh: materialises all three; refuses overwrite w/o --force (exit 1);
    --force rebuilds — VERIFIED.
```

## Unresolved issues

- None blocking. M2 implementation decisions recorded under Technical decisions.

## Exact next steps

1. M5: `scripts/capture_fixtures.py` — launch materialised v1.0 headless via the adapter
   protocol, execute scripted gameplay (explore → collect_scrap ×N → craft_coil →
   talk_ren → restore_power → save_game), copy saves into `examples/demo-project/fixtures/`
   (outpost-v1.0-earlygame/midgame/endgame.save); ALSO capture a v1.1-era save (schema 2)
   for migration testing. Record capture commands + sha256 hashes here.
2. M6: `tests/e2e/test_godot_adapter.py` (pytest, skipif godot absent): ProcessAdapter
   conformance (hello/load_save/observe/actions/terminate) against materialised builds;
   compatibility scenario via ProjectServices + RunOrchestrator.run_scenario with
   `abilities-never-lost` set_compare contract → verdict regression for (1.0,1.1), pass
   for (1.0,1.2); migration test: schema-1 fixture into v1.1 (1→2, flags dropped) vs
   v1.2 (1→3, flags survive). Run `.venv/bin/python -m pytest tests/e2e/ -q`; record output.
3. Optionally `examples/demo-project/continuitylab.json` registering the three versions
   (versions need `metadata: {"game_id": "echoes-of-outpost-7"}` for the engine's
   game_id check; launch.command uses the M1-verified invocation + XDG_DATA_HOME env).
4. Update this handoff after M5/M6; final message to lead.

## Verified vs unfinished

**Verified:** M1 stdin/stdout recipe; M2 game project (UI + adapter modes run clean);
M3 adapter protocol (all methods + gameplay sequence + failure cases); M4 three snapshots
materialise + real code differences (v1.1 scan regression confirmed by execution).
**Unfinished:** M5 (fixture capture), M6 (e2e tests), demo-project config.