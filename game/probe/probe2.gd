extends SceneTree
# M1 probe phase A2: semantics of OS stdin methods + stdio FileAccess write.

func _initialize():
	print("PROBE2 stdin_type=", OS.get_stdin_type())
	print("PROBE2 stdout_type=", OS.get_stdout_type())
	print("PROBE2 stderr_type=", OS.get_stderr_type())
	# read string from stdin (input: echo '{"x":1}')
	var s := OS.read_string_from_stdin()
	print("PROBE2 read_string_from_stdin -> [", s, "] len=", s.length())
	var s2 := OS.read_string_from_stdin()
	print("PROBE2 second read -> [", s2, "] len=", s2.length())
	# stdout write via stdio FileAccess + flush
	var w := FileAccess.open("stdio", FileAccess.WRITE)
	if w != null:
		w.store_line("{\"probe2\":\"stdio-write-ok\"}")
		w.flush()
		print("PROBE2 wrote via stdio FileAccess")
	else:
		print("PROBE2 stdio WRITE open FAIL err=", FileAccess.get_open_error())
	quit()
