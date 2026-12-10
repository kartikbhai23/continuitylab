extends RefCounted
# Deterministic canonical JSON + SHA-256 for observation state hashes.
# Referenced via preload() (NOT class_name: global class names need a
# prebuilt class cache, which fresh headless projects don't have).
# The engine re-canonicalises observations itself; this hash is informational
# (reported in load_save results) but must be stable for identical state.

static func hash_observation(observation: Dictionary) -> String:
	var canonical := _canonical(observation)
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(canonical.to_utf8_buffer())
	var digest: PackedByteArray = ctx.finish()
	return digest.hex_encode()


static func _canonical(value) -> String:
	if value is Dictionary:
		var keys: Array = value.keys()
		keys.sort()
		var parts: Array = []
		for key in keys:
			parts.append(_json_string(String(key)) + ":" + _canonical(value[key]))
		return "{" + ",".join(parts) + "}"
	if value is Array:
		var parts: Array = []
		for element in value:
			parts.append(_canonical(element))
		return "[" + ",".join(parts) + "]"
	return JSON.stringify(value)


static func _json_string(text: String) -> String:
	return JSON.stringify(text)