extends SceneTree
# M1 probe phase A: enumerate stdin/stdout capabilities of this Godot binary.

func _initialize():
	print("PROBE engine=", Engine.get_version_info())
	print("PROBE display_server=", DisplayServer.get_name())

	# --- OS methods that look stdin/stdout/arg related ---
	var os_methods: Array = []
	for m in ClassDB.class_get_method_list("OS"):
		os_methods.append(String(m["name"]))
	var os_interesting: Array = []
	for n in os_methods:
		var ln := String(n).to_lower()
		if "std" in ln or "arg" in ln or "cmdline" in ln or "pipe" in ln or "env" in ln:
			os_interesting.append(n)
	print("PROBE OS interesting methods: ", os_interesting)

	# --- FileAccess methods ---
	var fa_methods: Array = []
	for m in ClassDB.class_get_method_list("FileAccess"):
		fa_methods.append(String(m["name"]))
	print("PROBE FileAccess methods: ", fa_methods)

	# --- Try open schemes for reading ---
	_try_open("stdio", FileAccess.READ)
	_try_open("stdio://", FileAccess.READ)
	_try_open("pipe://", FileAccess.READ)
	_try_open("/dev/stdin", FileAccess.READ)
	_try_open("/dev/fd/0", FileAccess.READ)

	# --- Try writing to stdout ---
	_try_open("/dev/stdout", FileAccess.WRITE)
	_try_open("stdio", FileAccess.WRITE)

	# --- cmdline user args ---
	if "get_cmdline_user_args" in os_methods:
		print("PROBE user_args=", OS.get_cmdline_user_args())
	else:
		print("PROBE no get_cmdline_user_args method")
	print("PROBE env CL_PROBE_ENV=", OS.get_environment("CL_PROBE_ENV"))

	# --- stdout write test via print() ---
	print("PROBE print-stdout-test")
	# --- stdout write test via /dev/stdout FileAccess ---
	var w = FileAccess.open("/dev/stdout", FileAccess.WRITE)
	if w != null:
		w.store_line("{\"probe\":\"dev-stdout-write-ok\"}")
		print("PROBE dev-stdout write OK")
	else:
		print("PROBE dev-stdout write FAIL err=", FileAccess.get_open_error())

	quit()


func _try_open(path: String, mode: int) -> void:
	var f = FileAccess.open(path, mode)
	if f != null:
		print("PROBE OPEN OK: ", path, " mode=", mode, " eof=", f.eof_reached())
	else:
		print("PROBE OPEN FAIL: ", path, " mode=", mode, " err=", FileAccess.get_open_error())
