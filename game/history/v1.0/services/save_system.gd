extends Node

const VersionInfo := preload("res://version.gd")

# SaveSystem — save/load/migrate (autoload).
#
# This build (v1.0) writes save schema 1 and reads schema 1 only.
# The save format is an internal detail: the observation shape exposed by the
# adapter is always the canonical §6 shape (tags/flags/current_region).
#
# Schema history (also in docs/handoffs/godot-game.md):
#   1 (v1.0): base shape. Terminal in this build — no migrations exist.

const SAVE_DIR := "saves"
const SAVE_NAME := "outpost7_save.json"
const MIGRATED_NAME := "migrated_save.json"


func save_path_user() -> String:
	return "user://%s/%s" % [SAVE_DIR, SAVE_NAME]


func default_migrate_path_user() -> String:
	return "user://%s/%s" % [SAVE_DIR, MIGRATED_NAME]


func save_game() -> Dictionary:
	var dir := DirAccess.open("user://")
	if dir != null:
		dir.make_dir_recursive(SAVE_DIR)
	var data := {
		"schema_version": VersionInfo.SAVE_SCHEMA_VERSION,
		"state": GameState.state.duplicate(true),
	}
	var file := FileAccess.open(save_path_user(), FileAccess.WRITE)
	if file == null:
		return {"ok": false, "error": "cannot write save file: %s" % save_path_user()}
	file.store_string(JSON.stringify(data, "  "))
	file.close()
	return {"ok": true, "save_path": ProjectSettings.globalize_path(save_path_user())}


func load_save_file(path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return _load_error("cannot read save file: %s" % path)
	var text := file.get_as_text()
	file.close()
	var data = JSON.parse_string(text)
	if typeof(data) != TYPE_DICTIONARY:
		return _load_error("save file is not a JSON object")
	if not data.has("schema_version"):
		return _load_error("save file has no schema_version")
	if not data.has("state") or typeof(data.state) != TYPE_DICTIONARY:
		return _load_error("save file has no state object")
	var file_schema := int(data.schema_version)
	if file_schema < 1:
		return _load_error("invalid schema_version: %d" % file_schema)
	if file_schema > VersionInfo.SAVE_SCHEMA_VERSION:
		return _load_error("save schema %d is newer than this build (%d)" % [file_schema, VersionInfo.SAVE_SCHEMA_VERSION])
	var steps: Array = []
	var migrated := false
	var schema := file_schema
	while schema < VersionInfo.SAVE_SCHEMA_VERSION:
		steps.append_array(_migrate_step(data, schema))
		schema += 1
		migrated = true
	GameState.load_state(data.state)
	var report := {"steps": steps, "from": str(file_schema), "to": str(VersionInfo.SAVE_SCHEMA_VERSION)}
	return {"ok": true, "migrated": migrated, "migration": report if migrated else null}


func migrate_save_file(path: String, _from_schema: String, to_schema: String, output_path: String) -> Dictionary:
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {"ok": false, "error": "cannot read save file: %s" % path}
	var data = JSON.parse_string(file.get_as_text())
	file.close()
	if typeof(data) != TYPE_DICTIONARY or not data.has("schema_version"):
		return {"ok": false, "error": "not a valid save file: %s" % path}
	# The file's own schema_version is authoritative; _from_schema is accepted
	# for protocol compatibility but the chain always starts from the file.
	var file_schema := int(data.schema_version)
	var target_schema := to_schema.to_int()
	if target_schema < file_schema:
		return {"ok": false, "error": "cannot downgrade save schema (%d -> %d)" % [file_schema, target_schema]}
	if target_schema > VersionInfo.SAVE_SCHEMA_VERSION:
		return {"ok": false, "error": "target schema %d is newer than this build (%d)" % [target_schema, VersionInfo.SAVE_SCHEMA_VERSION]}
	var steps: Array = []
	var schema := file_schema
	while schema < target_schema:
		steps.append_array(_migrate_step(data, schema))
		schema += 1
	if output_path.is_empty():
		var dir := DirAccess.open("user://")
		if dir != null:
			dir.make_dir_recursive(SAVE_DIR)
		output_path = default_migrate_path_user()
	# Keep migrated save files clean: JSON parsing yields floats; normalize
	# integer-valued floats back to int before writing.
	if data.has("state") and typeof(data.state) == TYPE_DICTIONARY:
		data.state = GameState.normalize_state_numbers(data.state)
	var out := FileAccess.open(output_path, FileAccess.WRITE)
	if out == null:
		return {"ok": false, "error": "cannot write migrated save to: %s" % output_path}
	out.store_string(JSON.stringify(data, "  "))
	out.close()
	return {
		"ok": true,
		"output_path": output_path,
		"migration_report": {"steps": steps, "from": str(file_schema), "to": str(target_schema)},
		"to_schema_version": str(target_schema),
	}


# One migration step: mutates `data` in place, returns step descriptions.
# v1.0: save schema 1 is terminal — no migration steps exist in this build.
func _migrate_step(_data: Dictionary, _from_schema: int) -> Array:
	return ["noop:schema 1 requires no migration"]


func _load_error(message: String) -> Dictionary:
	return {"ok": false, "error": message, "migrated": false, "migration": null}