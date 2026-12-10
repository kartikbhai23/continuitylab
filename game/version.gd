extends RefCounted
# Build identity for this snapshot of Echoes of Outpost 7.
# Referenced via preload() (NOT class_name: global class names need a
# prebuilt class cache, which fresh headless projects don't have).
#
# Each version tree (game/ = v1.2, game/history/v1.0/, game/history/v1.1/)
# carries its own version.gd; scripts/materialise_versions.sh copies whole
# trees into build/. Never edit one snapshot's constants from another.

const GAME_ID := "echoes-of-outpost-7"
const GAME_VERSION := "1.2.0"
const PROTOCOL_VERSION := 1

# Save schema written by this build and the highest schema it can read/migrate.
# v1.2 = schema 3 (see services/save_system.gd for the schema history).
const SAVE_SCHEMA_VERSION := 3