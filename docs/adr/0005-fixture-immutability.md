# ADR-0005: Fixture immutability and session isolation

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

Historical saves are evidence. Migration experiments, candidate-version loads and
exploration must never mutate the originals, and concurrent/sequential runs must not
interfere. Options: copy-on-use temporary directories vs in-place operation with
locking vs content-addressed global store.

## Decision

1. Fixtures live in the Save Museum as **write-once, read-only, content-addressed**
   files (`museum/fixtures/<id>/<sha256>.bin`); hashes are verified on every read.
2. Every run creates a **temporary session working directory**; fixtures are copied
   in; migrations and experiments operate only on those copies; the directory is
   removed after the run (retained on demand for debugging via `--keep-workdir`).
3. Each adapter session gets its own game-process working directory and save path
   inside the session directory, so baseline and candidate instances are fully isolated.

## Consequences

- Positive: originals are provably untouched (verifiable by hash before/after runs);
  runs are reproducible and parallel-safe; crash residue is contained.
- Negative: disk usage per run (bounded by fixture size; documented).
- The acceptance criterion "historical saves remain unchanged after any run" is
  enforced by a dedicated test that hashes fixtures before and after full runs.