extends RefCounted
# Build identity for this snapshot of Echoes of Outpost 7.
# Referenced via preload() (NOT class_name: global class names need a
# prebuilt class cache, which fresh headless projects don't have).

const GAME_ID := "echoes-of-outpost-7"
const GAME_VERSION := "1.0.0"
const PROTOCOL_VERSION := 1

# Save schema written by this build and the highest schema it can read/migrate.
# v1.0 = schema 1 (base shape; terminal — no migrations exist in this build).
const SAVE_SCHEMA_VERSION := 1