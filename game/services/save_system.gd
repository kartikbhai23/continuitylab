extends Node

const VersionInfo := preload("res://version.gd")

# SaveSystem — save/load/migrate (autoload).
#
# This build (v1.2) writes save schema 3 and reads/migrates schemas 1..3.
# The save format is an internal detail: the observation shape exposed by the
# adapter is always the canonical §6 shape (tags/flags/current_region).
#
# Schema history (also in docs/handoffs/godot-game.md):
#   1 (v1.0): base shape.
#   2 (v1.1): restructure — inventory tags->keywords, world.current_region->
#             current, adds meta. v1.1's 1->2 migration DROPPED
#             npc.dialogue.ren.flags (REGRESSION). v1.2's 1->2 migration
#             carries flags->dialogue_flags instead (FIX).
#   3 (v1.2): restructure reverted — keywords->tags, current->current_region,
#             dialogue_flags->flags (FIX: flags survive the whole chain).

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
func _migrate_step(data: Dictionary, from_schema: int) -> Array:
	var steps: Array = []
	match from_schema:
		1:
			# Schema 1 -> 2: the 1.1.0 restructure.
			# FIX(v1.2): v1.1's migration dropped npc.dialogue.ren.flags; this
			# migration carries them over as dialogue_flags so the 2->3 step can
			# restore them. Flags survive the full 1->2->3 chain.
			if data.state.has("inventory") and typeof(data.state.inventory) == TYPE_DICTIONARY \
					and data.state.inventory.has("items"):
				var items: Dictionary = data.state.inventory.items
				for item_id in items:
					var item: Dictionary = items[item_id]
					if item.has("tags"):
						item.keywords = item.tags
						item.erase("tags")
						steps.append("rename:inventory.items.%s.tags->keywords" % item_id)
			if data.state.has("world") and typeof(data.state.world) == TYPE_DICTIONARY \
					and data.state.world.has("current_region"):
				data.state.world.current = data.state.world.current_region
				data.state.world.erase("current_region")
				steps.append("rename:world.current_region->current")
			if data.state.has("npc") and typeof(data.state.npc) == TYPE_DICTIONARY \
					and data.state.npc.has("dialogue") and typeof(data.state.npc.dialogue) == TYPE_DICTIONARY \
					and data.state.npc.dialogue.has("ren"):
				var ren: Dictionary = data.state.npc.dialogue.ren
				if ren.has("flags"):
					ren.dialogue_flags = ren.flags
					ren.erase("flags")
					steps.append("rename:npc.dialogue.ren.flags->dialogue_flags")
			data.state.meta = {"migrated_from": "1", "by": "outpost-7"}
			steps.append("default:meta section added")
		2:
			# Schema 2 -> 3: revert the 1.1.0 restructure.
			# FIX(v1.2): dialogue_flags are restored to flags (v1.1 lost them
			# during 1->2); tags and current_region are restored as well.
			if data.state.has("inventory") and typeof(data.state.inventory) == TYPE_DICTIONARY \
					and data.state.inventory.has("items"):
				var items: Dictionary = data.state.inventory.items
				for item_id in items:
					var item: Dictionary = items[item_id]
					if item.has("keywords"):
						item.tags = item.keywords
						item.erase("keywords")
						steps.append("rename:inventory.items.%s.keywords->tags" % item_id)
			if data.state.has("world") and typeof(data.state.world) == TYPE_DICTIONARY \
					and data.state.world.has("current"):
				data.state.world.current_region = data.state.world.current
				data.state.world.erase("current")
				steps.append("rename:world.current->current_region")
			if data.state.has("npc") and typeof(data.state.npc) == TYPE_DICTIONARY \
					and data.state.npc.has("dialogue") and typeof(data.state.npc.dialogue) == TYPE_DICTIONARY \
					and data.state.npc.dialogue.has("ren"):
				var ren: Dictionary = data.state.npc.dialogue.ren
				if ren.has("dialogue_flags"):
					ren.flags = ren.dialogue_flags
					ren.erase("dialogue_flags")
					steps.append("rename:npc.dialogue.ren.dialogue_flags->flags")
				elif not ren.has("flags"):
					ren.flags = {}
					steps.append("default:npc.dialogue.ren.flags={}")
			if data.state.has("meta"):
				data.state.erase("meta")
				steps.append("remove:meta section")
		_:
			steps.append("noop:schema %d requires no migration" % from_schema)
	return steps


func _load_error(message: String) -> Dictionary:
	return {"ok": false, "error": message, "migrated": false, "migration": null}