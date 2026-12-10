# Echoes of Outpost 7 — Release Notes

In-world maintenance log for the outpost terminal software.

## 1.2.0 — Compatibility fix (current build)

- **Save migration repaired.** Engineer Ren's conversation memory (dialogue
  flags) is preserved when older saves are migrated forward (schema 1 → 3).
  This release is a compatibility fix; no gameplay rules changed.
- **Reactor reward in place.** Completing the reactor power restoration grants
  the `scan` ability, per the original engineering charter.
- **Save format restructure reverted.** The 1.1.0 inventory `keywords` field is
  back to `tags`; `world.current` is back to `world.current_region`. Migration
  from 1.1.0-era saves is lossless.

## 1.1.0 — Comms update

See `history/v1.1/RELEASNOTES.md` for the original notes.

## 1.0.0 — Initial release

See `history/v1.0/RELEASNOTES.md`.