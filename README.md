# ContinuityLab

**Local-first cross-version gameplay compatibility laboratory.**

Game updates break player saves in ways that "the save loads fine" never tells you.
ContinuityLab detects *behavioural* regressions — broken quest progression, lost
abilities, unreachable regions, inventory corruption, crafting exploits, save/reload
drift — by loading historical saves into both a baseline and a candidate game
version, executing equivalent semantic gameplay actions, and comparing the results
against declared behavioural compatibility contracts.

```
baseline game (v1.0)  ──▶  load historical save  ──▶  run actions  ──▶  observations ──┐
                                                                                        ├─▶ contracts ─▶ regressions
candidate game (v1.1) ──▶  migrate + load save   ──▶  run actions  ──▶  observations ──┘        │
                                                                                                 ▼
                                              first divergence ─▶ minimisation ─▶ reproducible evidence
```

## Why

Save-compatibility tooling answers *"can the save be loaded?"*. Players care about
*"can I keep playing?"*. A migration can succeed structurally while silently breaking
quest chains, deleting abilities, duplicating items, or locking regions forever.
ContinuityLab investigates the continuation, not just the load.

## Features

- **Engine-independent compatibility engine** — scenarios, save fixtures, semantic
  actions, canonical observations, behavioural comparison, structured reports.
- **Declarative behavioural contracts** — express compatibility expectations
  ("completed quests stay completed") without writing code; approve intentional
  changes explicitly. No arbitrary code execution in contract files.
- **Game adapter protocol** — versioned JSON messages over stdio; a reference
  Godot 4 adapter ships with the project.
- **Bounded scenario exploration** — deterministic, seeded, state-deduplicated
  traversal with honest completeness reporting.
- **Regression minimisation** — delta-debugging-style reduction of failing action
  sequences, each candidate validated in a fresh isolated run.
- **Save Museum** — immutable, hashed historical save fixtures with compatibility
  history and validation status.
- **Local web dashboard** — project overview, version comparison, contract editor,
  live exploration, regression inspector, side-by-side timelines, report export.
- **CLI + release gate** — scriptable workflows with stable exit codes and a
  GitHub Actions gate that fails a release when contracts are violated.

Everything runs locally. No telemetry. No external AI services. No accounts.

## Quick start

```bash
# Requires Python 3.11+
python -m venv .venv && .venv/bin/pip install -e ".[dev]"

# One-command self-contained demo: scaffolds a project, registers a baseline and
# a regressed candidate (mock adapter — no Godot needed), runs the scenario,
# minimises the failure and exits 1 on the detected regression.
continuitylab demo

# Inspect it in the local dashboard + API
continuitylab serve --project demo-project   # http://127.0.0.1:8765
```

See [docs/](docs/) for the adapter protocol, contract format, testing strategy and
limitations, and [PROJECT_CHARTER.md](PROJECT_CHARTER.md) for scope and acceptance
criteria.

## Demonstration game

**Echoes of Outpost 7** is a small science-fiction exploration RPG bundled as a
realistic integration target: an abandoned research outpost on a distant moon,
with inventory, crafting, energy management, NPC dialogue, quest progression,
locked sectors and versioned saves. Three game versions ship with it — a stable
1.0 baseline, a 1.1 candidate containing deliberately documented regressions, and
a 1.2 corrected build — so every detection claim is reproducible.

The game and its `cl_protocol:1` reference adapter live in [game/](game/) with
version snapshots in `game/history/`. Materialise the builds and run the real-game
end-to-end suite (requires a Godot 4.x binary):

```bash
./scripts/materialise_versions.sh --force
.venv/bin/python -m pytest tests/e2e/test_godot_adapter.py -q
```

## Status

Pre-release. See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md) for what is
implemented, tested and verified.

## License

MIT — see [LICENSE](LICENSE).