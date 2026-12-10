# ADR-0004: Demonstration game and reference adapter — Godot 4 (GDScript)

- **Status:** Accepted
- **Date:** 2026-12-10

## Context

ContinuityLab needs (a) a realistic integration target proving the adapter protocol
works against a real game with real systems, and (b) a demonstration that is enjoyable
as a standalone experience. The environment provides Godot 4.7.2 (official build) and
the managed Godot tooling. Candidates: Godot 4, Unity (not installed), custom engine
(rejected: scope), existing open-source games (licensing/integration risk).

## Decision

**Echoes of Outpost 7** is built as a Godot 4.7 project (2D, GDScript) with the
reference ContinuityLab adapter implemented as a project addon (autoload node). The
game is playable with keyboard/mouse and simultaneously drivable through the adapter's
semantic action interface. Three versions (1.0 baseline, 1.1 candidate with documented
regressions, 1.2 corrected) are maintained as git tags of the game project and
materialised into isolated build directories by `scripts/materialise_versions.sh`.

## Consequences

- Positive: installed, supported engine; GDScript makes the adapter small and readable;
  git-tag versioning mirrors real developer workflows; headless execution makes
  automated capture and testing reliable.
- Negative: Godot is one engine; the protocol is kept engine-independent and the
  adapter contract is documented so other engines can integrate later.
- GPU-heavy creative tooling (Blender/ComfyUI/audio) is used only through the managed
  resource-coordination workflow, never competing with test runs.