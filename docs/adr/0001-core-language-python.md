# ADR-0001: Core language and runtime

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

ContinuityLab needs a core engine that is testable, portable across Linux/macOS/Windows
for a developer audience, and rich in tooling for JSON processing, subprocess
supervision, HTTP APIs and testing. Candidates considered: Python, Rust, Go, TypeScript/Node.

## Decision

The compatibility engine, CLI, API and tooling are implemented in **Python 3.11+**.

## Consequences

- Positive: fastest path to a well-tested engine; pydantic gives strict validation at
  every boundary; pytest ecosystem; uv gives reproducible installs; the Godot adapter
  side stays in GDScript regardless, so engine language is decoupled from game engines.
- Negative: Python performance is irrelevant here (the engine orchestrates subprocesses;
  heavy work happens in game processes); distribution requires a Python runtime, which is
  documented as a prerequisite.
- Deviations from the recommended stack must be recorded here or in a new ADR.