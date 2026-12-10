# Echoes of Outpost 7 — compatibility demo project

This directory is a ready-made **ContinuityLab project** for the *Echoes of
Outpost 7* demonstration game: a small headless Godot 4 sci-fi exploration RPG
whose state is exposed over the `cl_protocol:1` adapter protocol.

It registers three game versions so the compatibility orchestrator can compare
them, and it ships captured save **fixtures** produced by real gameplay.

## The three versions

| version_id | game version | save schema | notes |
|---|---|---|---|
| `outpost-1.0` | 1.0.0 | 1 | baseline; `restore_power` unlocks the `scan` ability |
| `outpost-1.1` | 1.1.0 | 2 | "comms update"; carries **two regressions** (see below) |
| `outpost-1.2` | 1.2.0 | 3 | compatibility fix; both regressions repaired |

The v1.1 regressions are real code differences (not simulated):

1. **`scan` ability never unlocked** — `restore_power` completes `q_reactor`
   but forgets to unlock the `scan` ability, so the reward chain is broken.
2. **Save migration drops `npc.dialogue.ren.flags`** — the schema 1→2 migration
   erases Engineer Ren's conversation-memory flags instead of carrying them
   over, so migrated saves lose that state.

v1.2 repairs both. The behavioural difference is detectable with a
`set_compare` contract over `abilities.unlocked` (see
`tests/e2e/test_godot_adapter.py`).

## Prerequisites

* A Godot 4.7.x binary. Point the engine at it with `CONTINUITYLAB_GODOT_BIN`
  (or set `tools.godot_bin` in `continuitylab.json`, or put `godot` on `PATH`).
* The three version snapshots materialised into `build/`:

  ```sh
  ./scripts/materialise_versions.sh          # from the repository root
  ```

  This copies `game/history/v1.0`, `game/history/v1.1` and `game/` (v1.2) into
  `build/game-v1.0/`, `build/game-v1.1/` and `build/game-v1.2/`. The launch
  commands in `continuitylab.json` reference those directories via
  `{project_dir}/../../build/...`.

## Fixtures

`fixtures/` holds save files captured by running real scripted gameplay through
the adapter (`scripts/capture_fixtures.py`); `fixtures/manifest.json` records
each file's schema version, SHA-256 and size.

| fixture | schema | purpose |
|---|---|---|
| `outpost-v1.0-earlygame.save` | 1 | early progression |
| `outpost-v1.0-midgame.save` | 1 | mid progression (used by the e2e scenario) |
| `outpost-v1.0-endgame.save` | 1 | late progression |
| `outpost-v1.1-midgame.save` | 2 | a v1.1-era save for migration testing |

Import a fixture into this project's museum before running a scenario that
references it, e.g. from Python:

```py
from continuitylab.config import Project
from continuitylab.services import ProjectServices

with ProjectServices(Project("examples/demo-project")) as svc:
    svc.fixtures.import_fixture(
        "examples/demo-project/fixtures/outpost-v1.0-midgame.save",
        fixture_id="midgame-v1",
        game_version_id="outpost-1.0",
        schema_version="1",
        tags=["midgame"],
    )
```

## Running the end-to-end tests

The authoritative, self-contained example is the e2e suite, which builds a
temporary project, imports the fixtures and drives the real Godot builds:

```sh
.venv/bin/python -m pytest tests/e2e/ -q
```

It asserts protocol conformance for all three versions, that the v1.1 migration
drops `ren.flags` while v1.2 preserves it, and that a baseline-v1.0 vs
candidate-v1.1 run is judged a **regression** while baseline-v1.0 vs
candidate-v1.2 **passes** under an `abilities-never-lost` contract.

## Notes

* `launch.env` is empty here so Godot uses its default user-data directory. For
  scenarios that call `save_game` on several versions at once, set a distinct
  `XDG_DATA_HOME` per version (as the e2e suite does) so the versions do not
  share one `user://saves/` location.
* The game is fully deterministic: `load_save` accepts `params.seed` but the
  state is seed-independent, so runs are reproducible.