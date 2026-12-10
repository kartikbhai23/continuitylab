extends Control

const VersionInfo := preload("res://version.gd")
const ClAdapter := preload("res://adapter/cl_adapter.gd")

# Main — mode selection (headless adapter vs UI) + UI construction.
#
# Adapter mode (headless): selected by the `--adapter` user arg (after `--`)
# or the CL_ADAPTER=1 env var. Runs the cl_protocol:1 stdio loop using the
# M1-verified pattern: blocking OS.read_string_from_stdin() on the main loop,
# print() responses to stdout, no threads (a thread blocked in stdin read
# prevents clean process exit). Launch with --no-header (NOT --quiet).
#
# UI mode: builds a minimal Control UI (status panel, action buttons, quest
# log, dialogue box) driving the SAME GameState.execute_action() functions as
# the adapter — the game is real, not just an adapter shell.

var _adapter_mode := false
var _adapter = null
var _loop_done := false

var _status_label: Label
var _dialogue_label: Label
var _log_label: Label
var _explore_option: OptionButton
var _topic_option: OptionButton


func _ready() -> void:
	_adapter_mode = _detect_adapter_mode()
	if _adapter_mode:
		_adapter = ClAdapter.new()
		printerr("[cl] adapter mode: game=%s version=%s save_schema=%d" % [
			VersionInfo.GAME_ID, VersionInfo.GAME_VERSION, VersionInfo.SAVE_SCHEMA_VERSION])
	else:
		_setup_ui()
		_refresh_ui()


func _detect_adapter_mode() -> bool:
	var user_args: Array = OS.get_cmdline_user_args()
	for arg in user_args:
		if String(arg) == "--adapter":
			return true
	return OS.get_environment("CL_ADAPTER") == "1"


func _process(_delta: float) -> void:
	if _adapter_mode and not _loop_done:
		_loop_done = true
		_run_adapter_loop()


func _run_adapter_loop() -> void:
	while true:
		var line := OS.read_string_from_stdin()
		if line.strip_edges() == "":
			printerr("[cl] stdin EOF — shutting down")
			break
		var response: String = _adapter.handle_line(line)
		if response != "":
			print(response)
		if _adapter.should_exit:
			printerr("[cl] terminate received — exiting")
			break
	get_tree().quit()


# ---------------------------------------------------------------- UI mode


func _setup_ui() -> void:
	var margin := MarginContainer.new()
	margin.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(margin)
	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 6)
	margin.add_child(vbox)

	var title := Label.new()
	title.text = "ECHOES OF OUTPOST 7 — v%s (save schema %d)" % [VersionInfo.GAME_VERSION, VersionInfo.SAVE_SCHEMA_VERSION]
	vbox.add_child(title)

	_status_label = Label.new()
	_status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	vbox.add_child(_status_label)

	_dialogue_label = Label.new()
	_dialogue_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_dialogue_label.text = "Ren: Outpost 7 still stands. Barely. What do you need?"
	vbox.add_child(_dialogue_label)

	# Travel row: region selector + explore button.
	var travel_row := HBoxContainer.new()
	vbox.add_child(travel_row)
	travel_row.add_child(_make_label("Travel to:"))
	_explore_option = OptionButton.new()
	for region_id in GameState.REGION_IDS:
		_explore_option.add_item(region_id)
	travel_row.add_child(_explore_option)
	var explore_button := Button.new()
	explore_button.text = "Explore"
	explore_button.pressed.connect(func() -> void: _do_action("explore", {"region": _selected_text(_explore_option)}))
	travel_row.add_child(explore_button)

	# Talk row: topic selector + talk button.
	var talk_row := HBoxContainer.new()
	vbox.add_child(talk_row)
	talk_row.add_child(_make_label("Talk to Ren:"))
	_topic_option = OptionButton.new()
	for topic in GameState.REN_TOPICS:
		_topic_option.add_item(topic)
	talk_row.add_child(_topic_option)
	var talk_button := Button.new()
	talk_button.text = "Talk"
	talk_button.pressed.connect(func() -> void: _do_action("talk_ren", {"topic": _selected_text(_topic_option)}))
	talk_row.add_child(talk_button)

	# Action grid.
	var actions := GridContainer.new()
	actions.columns = 3
	actions.add_theme_constant_override("h_separation", 6)
	vbox.add_child(actions)
	_add_button(actions, "Collect scrap x1", func() -> void: _do_action("collect_scrap", {"amount": 1}))
	_add_button(actions, "Collect scrap x3", func() -> void: _do_action("collect_scrap", {"amount": 3}))
	_add_button(actions, "Craft coil", func() -> void: _do_action("craft_coil", {"amount": 1}))
	_add_button(actions, "Craft medkit", func() -> void: _do_action("craft_medkit", {}))
	_add_button(actions, "Restore power", func() -> void: _do_action("restore_power", {}))
	_add_button(actions, "Restore comms", func() -> void: _do_action("restore_comms", {}))
	_add_button(actions, "Scan area", func() -> void: _do_action("scan_area", {}))
	_add_button(actions, "Rest", func() -> void: _do_action("rest", {}))
	_add_button(actions, "Save game", func() -> void: _do_action("save_game", {}))

	_log_label = Label.new()
	_log_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_log_label.text = "Ready."
	vbox.add_child(_log_label)


func _make_label(text: String) -> Label:
	var label := Label.new()
	label.text = text
	return label


func _add_button(parent: Container, text: String, handler: Callable) -> void:
	var button := Button.new()
	button.text = text
	button.pressed.connect(handler)
	parent.add_child(button)


func _selected_text(option: OptionButton) -> String:
	if option.selected < 0:
		return ""
	return option.get_item_text(option.selected)


func _do_action(action_id: String, params: Dictionary) -> void:
	var result := GameState.execute_action(action_id, params)
	if bool(result.get("ok", false)):
		var message := "%s: ok" % action_id
		if result.has("save_path"):
			message += " — saved to %s" % String(result.get("save_path"))
		_set_log(message)
		if action_id == "talk_ren":
			_dialogue_label.text = GameState.ren_line(_selected_text(_topic_option))
	else:
		_set_log("%s failed: %s" % [action_id, String(result.get("error", "unknown error"))])
	_refresh_ui()


func _set_log(message: String) -> void:
	if _log_label != null:
		_log_label.text = message


func _refresh_ui() -> void:
	if _status_label == null:
		return
	var observation := GameState.observe()
	var lines: Array = []
	lines.append("Energy: %d/%d    Region: %s" % [
		int(observation.energy["current"]), int(observation.energy["max"]),
		String(observation.world.current_region)])
	lines.append("Quests:")
	for quest_id in observation.quests:
		var quest: Dictionary = observation.quests[quest_id]
		lines.append("  %s: %s (stage %d)" % [quest_id, String(quest.status), int(quest.stage)])
	var abilities: Array = observation.abilities.unlocked
	lines.append("Abilities: " + (", ".join(abilities) if not abilities.is_empty() else "(none)"))
	var inventory_parts: Array = []
	for item_id in observation.inventory.items:
		var item: Dictionary = observation.inventory.items[item_id]
		if int(item.count) > 0:
			inventory_parts.append("%s x%d" % [item_id, int(item.count)])
	lines.append("Inventory: " + (", ".join(inventory_parts) if not inventory_parts.is_empty() else "(empty)"))
	var region_parts: Array = []
	for region_id in observation.world.regions:
		var region: Dictionary = observation.world.regions[region_id]
		var marker := "unknown"
		if bool(region.discovered):
			marker = "discovered"
		elif bool(region.accessible):
			marker = "accessible"
		region_parts.append("%s (%s)" % [region_id, marker])
	lines.append("Regions: " + ", ".join(region_parts))
	_status_label.text = "\n".join(lines)