extends Node

const VersionInfo := preload("res://version.gd")

# SaveSystem — save/load/migrate (autoload).
#
# This build (v1.1) writes save schema 2 and reads/migrates schemas 1..2.
# The observation shape exposed by the adapter is ALWAYS the canonical §6 shape
# (tags/flags/current_region); the save format is an internal detail.
#
# Schema history (also in docs/handoffs/godot-game.md):
#   1 (v1.0): base shape (== canonical observation shape).
#   2 (v1.1): comms-update restructure — inventory tags->keywords,
#             world.current_region->current, adds meta, ren.flags->dialogue_flags.
#             Terminal in this build.
#
# On-disk consistency: save_game serialises the canonical state INTO the
# schema-2 on-disk shape (_serialize_state, which carries flags correctly), and
# load_save_file deserialises it back (_deserialize_state). The 1->2 MIGRATION
# (_migrate_step) is a separate code path and contains the regression: it drops
# ren.flags instead of carrying them to dialogue_flags.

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
		"state": _serialize_state(GameState.state.duplicate(true)),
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
	# data.state is now in the schema-2 on-disk shape; deserialise to canonical.
	GameState.load_state(_deserialize_state(data.state))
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


# Serialise the canonical state INTO the schema-2 on-disk shape. This is the
# save_game path and it carries ren.flags correctly (as dialogue_flags).
func _serialize_state(canonical: Dictionary) -> Dictionary:
	var on_disk := canonical.duplicate(true)
	if on_disk.has("inventory") and typeof(on_disk.inventory) == TYPE_DICTIONARY \
			and on_disk.inventory.has("items"):
		var items: Dictionary = on_disk.inventory.items
		for item_id in items:
			var item: Dictionary = items[item_id]
			if item.has("tags"):
				item.keywords = item.tags
				item.erase("tags")
	if on_disk.has("world") and typeof(on_disk.world) == TYPE_DICTIONARY \
			and on_disk.world.has("current_region"):
		on_disk.world.current = on_disk.world.current_region
		on_disk.world.erase("current_region")
	if on_disk.has("npc") and typeof(on_disk.npc) == TYPE_DICTIONARY \
			and on_disk.npc.has("dialogue") and typeof(on_disk.npc.dialogue) == TYPE_DICTIONARY \
			and on_disk.npc.dialogue.has("ren"):
		var ren: Dictionary = on_disk.npc.dialogue.ren
		if ren.has("flags"):
			ren.dialogue_flags = ren.flags
			ren.erase("flags")
	on_disk.meta = {"schema": "2", "by": "outpost-7"}
	return on_disk


# Deserialise the schema-2 on-disk shape back to the canonical state.
func _deserialize_state(on_disk: Dictionary) -> Dictionary:
	var canonical := on_disk.duplicate(true)
	if canonical.has("inventory") and typeof(canonical.inventory) == TYPE_DICTIONARY \
			and canonical.inventory.has("items"):
		var items: Dictionary = canonical.inventory.items
		for item_id in items:
			var item: Dictionary = items[item_id]
			if item.has("keywords"):
				item.tags = item.keywords
				item.erase("keywords")
	if canonical.has("world") and typeof(canonical.world) == TYPE_DICTIONARY \
			and canonical.world.has("current"):
		canonical.world.current_region = canonical.world.current
		canonical.world.erase("current")
	if canonical.has("npc") and typeof(canonical.npc) == TYPE_DICTIONARY \
			and canonical.npc.has("dialogue") and typeof(canonical.npc.dialogue) == TYPE_DICTIONARY \
			and canonical.npc.dialogue.has("ren"):
		var ren: Dictionary = canonical.npc.dialogue.ren
		if ren.has("dialogue_flags"):
			ren.flags = ren.dialogue_flags
			ren.erase("dialogue_flags")
		# If dialogue_flags is absent (e.g. dropped by the 1->2 migration
		# regression), flags stays absent and GameState._ensure_shape defaults
		# it to {} — the conversation memory is genuinely lost.
	if canonical.has("meta"):
		canonical.erase("meta")
	return canonical


# One migration step: mutates `data` in place, returns step descriptions.
func _migrate_step(data: Dictionary, from_schema: int) -> Array:
	var steps: Array = []
	match from_schema:
		1:
			# Schema 1 -> 2: the comms-update restructure.
			# REGRESSION(v1.1): npc.dialogue.ren.flags is NOT carried over —
			# Engineer Ren's conversation memory is lost when older saves are
			# migrated. (v1.2 carries flags->dialogue_flags instead.)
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
			# REGRESSION(v1.1): the comms-update restructure erases ren.flags but
			# the carry-over to dialogue_flags was omitted, so conversation memory
			# is lost for migrated saves. (v1.2 sets dialogue_flags before erasing.)
			if data.state.has("npc") and typeof(data.state.npc) == TYPE_DICTIONARY \
					and data.state.npc.has("dialogue") and typeof(data.state.npc.dialogue) == TYPE_DICTIONARY \
					and data.state.npc.dialogue.has("ren"):
				var ren: Dictionary = data.state.npc.dialogue.ren
				if ren.has("flags"):
					ren.erase("flags")
			data.state.meta = {"migrated_from": "1", "by": "outpost-7"}
			steps.append("default:meta section added")
		_:
			steps.append("noop:schema %d requires no migration" % from_schema)
	return steps


func _load_error(message: String) -> Dictionary:
	return {"ok": false, "error": message, "migrated": false, "migration": null}