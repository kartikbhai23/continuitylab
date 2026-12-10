extends Node
# GameState — canonical semantic game state + every semantic action (autoload).
#
# Single source of truth: the headless cl_protocol adapter and the UI mode both
# call execute_action() here. No rendering, no I/O, no wall-clock, no
# randomness: every action is a deterministic function of (state, params).
#
# Observation shape (docs/ADAPTER_PROTOCOL.md §6, "outpost-observations/1"):
#   quests:    {id: {status, stage}}
#   inventory: {items: {id: {count, tags}}}
#   abilities: {unlocked: [id]}
#   world:     {current_region, regions: {id: {accessible, discovered}}}
#   npc:       {dialogue: {ren: {stage, flags}}}
#   energy:    {current, max}

const ENERGY_MAX := 100

# Action energy costs (documented; deterministic).
const COST_EXPLORE := 5
const COST_COLLECT := 1
const COST_CRAFT := 2
const COST_SCAN := 3

const QUEST_IDS := ["q_reactor", "q_comms", "q_medbay"]
const ITEM_IDS := ["scrap", "coil", "medkit", "fuel_cell"]
const REGION_IDS := ["outpost", "lab", "comms_array", "med_bay", "reactor_core"]
const REN_TOPICS := ["general", "reactor", "comms", "scrap", "medbay"]

# Regions belonging to each scan area (scan_area discovers all regions of the
# area containing the current region).
const AREA_REGIONS := {
	"outpost": ["outpost", "med_bay"],
	"med_bay": ["outpost", "med_bay"],
	"lab": ["lab"],
	"reactor_core": ["reactor_core"],
	"comms_array": ["comms_array"],
}

var state := {}


func _ready() -> void:
	reset_to_initial()


func reset_to_initial() -> void:
	state = {
		"quests": {
			"q_reactor": {"status": "active", "stage": 0},
			"q_comms": {"status": "locked", "stage": 0},
			"q_medbay": {"status": "active", "stage": 0},
		},
		"inventory": {
			"items": {
				"scrap": {"count": 0, "tags": ["resource", "material"]},
				"coil": {"count": 0, "tags": ["crafted", "component"]},
				"medkit": {"count": 0, "tags": ["crafted", "medical"]},
				"fuel_cell": {"count": 0, "tags": ["resource", "power"]},
			}
		},
		"abilities": {"unlocked": []},
		"world": {
			"current_region": "outpost",
			"regions": {
				"outpost": {"accessible": true, "discovered": true},
				"lab": {"accessible": false, "discovered": false},
				"comms_array": {"accessible": false, "discovered": false},
				"med_bay": {"accessible": true, "discovered": false},
				"reactor_core": {"accessible": false, "discovered": false},
			},
		},
		"npc": {"dialogue": {"ren": {"stage": 0, "flags": {}}}},
		"energy": {"current": ENERGY_MAX, "max": ENERGY_MAX},
	}
	_ensure_shape()


func observe() -> Dictionary:
	# Deep copy: callers must not be able to mutate live state through it.
	return state.duplicate(true)


func load_state(new_state: Dictionary) -> void:
	state = normalize_state_numbers(new_state.duplicate(true))
	_ensure_shape()


# JSON parsing in this engine build yields floats for ALL numbers (verified:
# JSON.parse_string('{"a": 7}') -> float 7.0). Normalize integer-valued floats
# back to int so loaded state matches fresh-state representation: stable state
# hashes across save/load cycles and clean save files.
func normalize_state_numbers(value):
	if value is Dictionary:
		for key in value:
			value[key] = normalize_state_numbers(value[key])
		return value
	if value is Array:
		for i in value.size():
			value[i] = normalize_state_numbers(value[i])
		return value
	if typeof(value) == TYPE_FLOAT:
		var as_float := float(value)
		if as_float == floor(as_float):
			return int(as_float)
	return value


# ---------------------------------------------------------------- actions


func execute_action(action_id: String, params: Dictionary) -> Dictionary:
	match action_id:
		"explore":
			return _act_explore(params)
		"collect_scrap":
			return _act_collect_scrap(params)
		"craft_coil":
			return _act_craft_coil(params)
		"craft_medkit":
			return _act_craft_medkit(params)
		"talk_ren":
			return _act_talk_ren(params)
		"restore_power":
			return _act_restore_power(params)
		"restore_comms":
			return _act_restore_comms(params)
		"scan_area":
			return _act_scan_area(params)
		"rest":
			return _act_rest(params)
		"save_game":
			return _act_save_game(params)
		_:
			return _fail("unknown action: %s" % action_id)


func _act_explore(params: Dictionary) -> Dictionary:
	var region := String(params.get("region", ""))
	if region.is_empty():
		return _fail("explore requires a region parameter")
	if not REGION_IDS.has(region):
		return _fail("unknown region: %s" % region)
	if not bool(state.world.regions[region].accessible):
		return _fail("region not accessible: %s" % region)
	if not _spend_energy(COST_EXPLORE):
		return _fail("not enough energy to explore (need %d)" % COST_EXPLORE)
	var was_discovered := bool(state.world.regions[region].discovered)
	state.world.current_region = region
	state.world.regions[region].discovered = true
	# One-time discovery reward: the lab's fuel cell cache.
	if region == "lab" and not was_discovered:
		_add_item("fuel_cell", 1)
	return _succeed()


func _act_collect_scrap(params: Dictionary) -> Dictionary:
	var amount := int(params.get("amount", 1))
	if amount < 1:
		amount = 1
	var region := String(state.world.current_region)
	if region != "lab" and region != "comms_array":
		return _fail("nothing to scavenge here; travel to the lab or the comms array")
	if not _spend_energy(COST_COLLECT):
		return _fail("not enough energy to collect scrap (need %d)" % COST_COLLECT)
	# Rich scavenging sites yield double.
	_add_item("scrap", 2 * amount)
	return _succeed()


func _act_craft_coil(params: Dictionary) -> Dictionary:
	var amount := int(params.get("amount", 1))
	if amount < 1:
		amount = 1
	if _item_count("scrap") < 2 * amount:
		return _fail("not enough scrap (need %d, have %d)" % [2 * amount, _item_count("scrap")])
	if not _spend_energy(COST_CRAFT):
		return _fail("not enough energy to craft (need %d)" % COST_CRAFT)
	_remove_item("scrap", 2 * amount)
	_add_item("coil", amount)
	# Crafting the first coil unlocks the override ability.
	if _item_count("coil") >= 1:
		_unlock_ability("override")
	return _succeed()


func _act_craft_medkit(_params: Dictionary) -> Dictionary:
	if _item_count("scrap") < 1:
		return _fail("not enough scrap (need 1)")
	if _item_count("coil") < 1:
		return _fail("not enough coil (need 1)")
	if not _spend_energy(COST_CRAFT):
		return _fail("not enough energy to craft (need %d)" % COST_CRAFT)
	_remove_item("scrap", 1)
	_remove_item("coil", 1)
	_add_item("medkit", 1)
	state.quests.q_medbay.status = "completed"
	state.quests.q_medbay.stage = 3
	return _succeed()


func _act_talk_ren(params: Dictionary) -> Dictionary:
	var topic := String(params.get("topic", "general"))
	if not REN_TOPICS.has(topic):
		topic = "general"
	var ren: Dictionary = state.npc.dialogue.ren
	ren.stage = int(min(int(ren.stage) + 1, 3))
	match topic:
		"reactor":
			ren.flags.warned_about_reactor = true
			state.quests.q_reactor.stage = int(max(int(state.quests.q_reactor.stage), 1))
		"comms":
			ren.flags.comms_briefed = true
		"scrap":
			if not bool(ren.flags.get("shared_scrap_cache", false)):
				ren.flags.shared_scrap_cache = true
				_add_item("scrap", 3)
		"medbay":
			ren.flags.medbay_briefed = true
	# q_comms unlocks when Ren has been spoken to at least once and the reactor
	# briefing has happened (q_reactor stage >= 1).
	if int(state.quests.q_reactor.stage) >= 1 and int(ren.stage) >= 1:
		if String(state.quests.q_comms.status) == "locked":
			state.quests.q_comms.status = "active"
			state.quests.q_comms.stage = 1
	_apply_derived_accessibility()
	return _succeed()


func _act_restore_power(_params: Dictionary) -> Dictionary:
	var quest: Dictionary = state.quests.q_reactor
	if String(quest.status) == "completed":
		return _fail("reactor power is already restored")
	if String(quest.status) != "active":
		return _fail("reactor quest is not active")
	if _item_count("coil") < 1:
		return _fail("requires a crafted coil")
	if String(state.world.current_region) != "reactor_core":
		return _fail("must be at the reactor core to restore power")
	_remove_item("coil", 1)
	quest.status = "completed"
	quest.stage = 3
	# REGRESSION(v1.1): the scan ability unlock was dropped in the comms-update
	# refactor — completing the reactor quest no longer grants scan.
	# (v1.2 restores it.)
	return _succeed()


func _act_restore_comms(_params: Dictionary) -> Dictionary:
	var quest: Dictionary = state.quests.q_comms
	if String(quest.status) != "active":
		return _fail("communications quest is not active")
	if _item_count("fuel_cell") < 1:
		return _fail("requires a fuel cell")
	if String(state.world.current_region) != "comms_array":
		return _fail("must be at the comms array to restore communications")
	_remove_item("fuel_cell", 1)
	quest.status = "completed"
	quest.stage = 3
	_unlock_ability("repair")
	return _succeed()


func _act_scan_area(_params: Dictionary) -> Dictionary:
	if not _has_ability("scan"):
		return _fail("scan ability not unlocked")
	if not _spend_energy(COST_SCAN):
		return _fail("not enough energy to scan (need %d)" % COST_SCAN)
	var region := String(state.world.current_region)
	var area: Array = AREA_REGIONS.get(region, [region])
	for region_id in area:
		if state.world.regions.has(region_id):
			state.world.regions[region_id].discovered = true
	return _succeed()


func _act_rest(_params: Dictionary) -> Dictionary:
	# Resting restores energy to max. It "costs a turn": it consumes one action
	# slot like any other action (no other mechanical cost; fully deterministic).
	state.energy["current"] = int(state.energy["max"])
	return _succeed()


func _act_save_game(_params: Dictionary) -> Dictionary:
	var result: Dictionary = SaveSystem.save_game()
	if not bool(result.get("ok", false)):
		return _fail(String(result.get("error", "save failed")))
	return _succeed({"save_path": String(result.get("save_path", ""))})


# ---------------------------------------------------------------- helpers


func _succeed(extra := {}) -> Dictionary:
	var result := {"ok": true, "error": null, "observation": observe()}
	for key in extra:
		result[key] = extra[key]
	return result


func _fail(message: String) -> Dictionary:
	return {"ok": false, "error": message, "observation": null}


func _item_count(item_id: String) -> int:
	if state.inventory.items.has(item_id):
		return int(state.inventory.items[item_id].count)
	return 0


func _add_item(item_id: String, amount: int) -> void:
	if not state.inventory.items.has(item_id):
		state.inventory.items[item_id] = {"count": 0, "tags": []}
	state.inventory.items[item_id].count = int(state.inventory.items[item_id].count) + amount


func _remove_item(item_id: String, amount: int) -> void:
	if state.inventory.items.has(item_id):
		state.inventory.items[item_id].count = max(0, int(state.inventory.items[item_id].count) - amount)


func _has_ability(ability_id: String) -> bool:
	var unlocked: Array = state.abilities.unlocked
	return unlocked.has(ability_id)


func _unlock_ability(ability_id: String) -> void:
	if not _has_ability(ability_id):
		var unlocked: Array = state.abilities.unlocked
		unlocked.append(ability_id)
		unlocked.sort()
		state.abilities.unlocked = unlocked


func _spend_energy(amount: int) -> bool:
	if int(state.energy["current"]) < amount:
		return false
	state.energy["current"] = int(state.energy["current"]) - amount
	return true


# Region accessibility is derived from quest/dialogue progression and is
# monotonic (a region that became accessible never becomes inaccessible again,
# so the regions-never-lost invariant holds).
func _apply_derived_accessibility() -> void:
	var ren_stage := int(state.npc.dialogue.ren.stage)
	var q_reactor_stage := int(state.quests.q_reactor.stage)
	var q_comms_status := String(state.quests.q_comms.status)
	var regions: Dictionary = state.world.regions
	if ren_stage >= 1:
		regions.lab.accessible = true
	if q_reactor_stage >= 1:
		regions.reactor_core.accessible = true
	if q_comms_status != "locked":
		regions.comms_array.accessible = true


# Defensive shape repair for loaded saves: fill missing keys with defaults so
# actions never crash on partial state. Never overwrites existing values.
func _ensure_shape() -> void:
	if not state.has("quests"):
		state.quests = {}
	for quest_id in QUEST_IDS:
		if not state.quests.has(quest_id):
			state.quests[quest_id] = {"status": "locked", "stage": 0}
		var quest: Dictionary = state.quests[quest_id]
		if not quest.has("status"):
			quest.status = "locked"
		if not quest.has("stage"):
			quest.stage = 0
	if not state.has("inventory"):
		state.inventory = {"items": {}}
	if not state.inventory.has("items"):
		state.inventory.items = {}
	for item_id in ITEM_IDS:
		if not state.inventory.items.has(item_id):
			state.inventory.items[item_id] = {"count": 0, "tags": []}
		var item: Dictionary = state.inventory.items[item_id]
		if not item.has("count"):
			item.count = 0
		if not item.has("tags"):
			item.tags = []
	if not state.has("abilities"):
		state.abilities = {"unlocked": []}
	if not state.abilities.has("unlocked"):
		state.abilities.unlocked = []
	if not state.has("world"):
		state.world = {"regions": {}}
	if not state.world.has("regions"):
		state.world.regions = {}
	if not state.world.has("current_region"):
		state.world.current_region = "outpost"
	for region_id in REGION_IDS:
		if not state.world.regions.has(region_id):
			state.world.regions[region_id] = {"accessible": false, "discovered": false}
		var region: Dictionary = state.world.regions[region_id]
		if not region.has("accessible"):
			region.accessible = false
		if not region.has("discovered"):
			region.discovered = false
	if not state.has("npc"):
		state.npc = {"dialogue": {}}
	if not state.npc.has("dialogue"):
		state.npc.dialogue = {}
	if not state.npc.dialogue.has("ren"):
		state.npc.dialogue.ren = {"stage": 0, "flags": {}}
	var ren: Dictionary = state.npc.dialogue.ren
	if not ren.has("stage"):
		ren.stage = 0
	if not ren.has("flags"):
		ren.flags = {}
	if not state.has("energy"):
		state.energy = {"current": ENERGY_MAX, "max": ENERGY_MAX}
	if not state.energy.has("current"):
		state.energy["current"] = ENERGY_MAX
	if not state.energy.has("max"):
		state.energy["max"] = ENERGY_MAX
	_apply_derived_accessibility()


# Dialogue lines for the UI (pure function of state; not part of the protocol).
func ren_line(topic: String) -> String:
	var ren: Dictionary = state.npc.dialogue.ren
	var stage := int(ren.stage)
	var flags: Dictionary = ren.flags
	match topic:
		"reactor":
			if bool(flags.get("warned_about_reactor", false)):
				return "Ren: The reactor coil burned out last cycle. Wind me a new one — two units of scrap will do it. The lab caches have plenty."
			return "Ren: Power's out again. The reactor core's dark. Get the briefing from me first, then we'll talk cores."
		"comms":
			if String(state.quests.q_comms.status) == "active":
				return "Ren: The comms array on the north ridge. It needs a fuel cell — the lab's storage locker had one, if you've explored it."
			return "Ren: Comms are down. Brief me on the reactor first — then we'll talk arrays."
		"scrap":
			if bool(flags.get("shared_scrap_cache", false)):
				return "Ren: I've already shown you the cache. Scavenge the lab and the comms array — those have the good stock."
			return "Ren: Here — three units of scrap from my personal cache. Don't tell command."
		"medbay":
			return "Ren: The medbay needs a medkit before the next shift. One scrap, one coil — standard issue."
		_:
			if stage >= 3:
				return "Ren: Keep the outpost alive, engineer. That's all any of us can do."
			return "Ren: Outpost 7 still stands. Barely. What do you need?"