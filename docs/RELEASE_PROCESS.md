# Release Process

How ContinuityLab is versioned, verified and (with owner approval) published.

## Versioning

- Semantic versioning `MAJOR.MINOR.PATCH` in `pyproject.toml` and
  `src/continuitylab/__init__.py::__version__` (kept in sync; the CLI reports it via
  `continuitylab --version`).
- `CHANGELOG.md` records every user-visible change under an `Unreleased` heading until
  a release cut.

## Pre-release verification (must all pass locally)

```bash
.venv/bin/python -m pytest tests/ -q            # unit + integration + available e2e
.venv/bin/python -m pytest tests/e2e/ -q        # Godot + dashboard e2e (needs binaries)
cd dashboard && npm run build                   # dashboard compiles to dist/
python -m build                                 # sdist + wheel in dist/
continuitylab demo --dir /tmp/rel-demo --force  # end-to-end detection sanity (exit 1)
```

The CI workflows mirror these steps:

- `.github/workflows/ci.yml` — pytest matrix (3.11–3.13), dashboard build, package build.
- `.github/workflows/release-gate.yml` — the compatibility release gate: scaffolds a
  project whose candidate carries a deliberate regression and asserts `continuitylab gate`
  **blocks** it (non-zero exit), plus a detection self-test.

## The compatibility release gate (for studios)

Wire the gate into your own CI so a game release is blocked when declared behavioural
contracts are violated:

```yaml
- run: pip install continuitylab
- run: continuitylab gate --project path/to/your-project
```

`continuitylab gate` reads `gate.requirements` from `continuitylab.json`, runs each
requirement's scenario against baseline and candidate, and exits:

| exit | meaning |
|---|---|
| 0 | all requirements satisfied |
| 1 | gate failure (a contract was violated) |
| 2 | configuration / usage error |
| 3 | execution / environment error |
| 4 | inconclusive (e.g. one-sided execution error) |

A non-zero exit fails the CI job and therefore blocks the release. Requirements may
allow `pass` / `waived` verdicts; waived changes are intentional and reviewed via the
contract waiver record (justification, approver, date, optional expiry).

## Cutting a release

1. Confirm the pre-release verification above is green and `CHANGELOG.md` is current.
2. Bump the version in `pyproject.toml` and `__init__.py`; move `Unreleased` notes under
   the new version heading with the date.
3. Commit, tag `vX.Y.Z`, and push **only with explicit owner approval** (see AGENTS.md
   rule 9 — nothing is published without approval).
4. Build distributions (`python -m build`), verify `twine check dist/*`, and upload to the
   package index / create the GitHub release — again only with owner approval.

## Honesty guarantees

- Incomplete exploration is reported as incomplete (`partial_*` outcomes, exit 4); it is
  never presented as proof that no regression exists.
- Minimised reproductions are labelled "locally minimised (ddmin); not proven globally
  shortest".
- Test results in documentation link to executable evidence; nothing is fabricated.