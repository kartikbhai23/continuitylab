# Testing guide

How ContinuityLab is tested, what each layer proves, and which checks are
mandatory for release candidates. The strategy itself is recorded in
`docs/adr/0006-testing-strategy.md`.

## Layers

| Layer | Location | Proves |
|---|---|---|
| Unit | `tests/unit/` | Core invariants: canonicalisation, path resolution, comparison rules, minimisation, museum hashing, report rendering. |
| Integration | `tests/integration/` | CLI/API/pipeline boundaries: run pipeline, gate exit codes, jobs, exploration, museum, process adapter supervision. |
| End-to-end | `tests/e2e/` | Real subprocess behaviour: the Godot reference adapter over stdio (`test_godot_adapter.py`) and the served dashboard in a real browser (`test_dashboard.py`). |

## Running the suite

```bash
.venv/bin/python -m pytest tests/ -q
```

The e2e layer **self-skips visibly** when its binaries are absent, so the
default suite is green on any machine. To run it fully:

- **Godot e2e:** set `CONTINUITYLAB_GODOT_BIN` to a Godot 4.x executable and
  `LIBGL_ALWAYS_SOFTWARE=1` for headless rendering on machines without a GPU:

  ```bash
  CONTINUITYLAB_GODOT_BIN=/path/to/godot LIBGL_ALWAYS_SOFTWARE=1 \
    .venv/bin/python -m pytest tests/e2e/test_godot_adapter.py -q
  ```

  Materialise the game version snapshots first with
  `./scripts/materialise_versions.sh --force` when a test needs multiple builds.

- **Browser e2e:** install the browser extra and the Chromium build:

  ```bash
  .venv/bin/pip install ".[browser-tests]"
  .venv/bin/playwright install chromium
  .venv/bin/python -m pytest tests/e2e/test_dashboard.py -q
  ```

  The dashboard must be built (`dashboard/dist` is a committed build artifact;
  rebuild with `cd dashboard && npm run build` after UI changes).

## Mandatory release-candidate checks

`.github/workflows/release-candidate.yml` (on `v*` tags and manual dispatch)
runs the e2e layers **without** self-skip tolerance: a skipped mandatory check
fails the workflow. It uses pinned, verified dependencies:

- Godot 4.7.2 stable, downloaded from the official release and asserted with
  `godot --version`.
- Playwright pinned to `1.65.3`, with a Chromium launch smoke before the e2e.

It also verifies both release-gate outcomes with
`./scripts/verify_gate_outcomes.sh`: a regressed candidate must be blocked
(exit 1) and a corrected candidate must pass (exit 0).

## Distribution verification

`.github/workflows/ci.yml` includes an `artifacts` job that installs the built
wheel and sdist into clean virtual environments and runs the suite against the
installed distributions, so packaging regressions (for example a missing
bundled dashboard) fail CI rather than reaching users.

## Invariants every change must preserve

- Canonical observations: identical game state produces identical observation
  JSON; the engine re-canonicalises adapter output at the boundary.
- Save Museum fixtures are write-once and hash-verified.
- Incomplete exploration is reported as incomplete (`partial_*` outcomes, gate
  exit 4); it is never presented as proof of absence.
- Minimised reproductions are labelled "locally minimised (ddmin); not proven
  globally shortest".
- Protocol violations, oversize messages and malformed JSON are handled as
  errors with bounded timeouts, never as hangs.