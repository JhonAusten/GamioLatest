extends SceneTree
## Godot launches the real Python bridge (in --simulate mode, no cameras needed)
## and scores answers that arrive over UDP.

var failures = 0
func check(label: String, ok: bool, extra: String = "") -> void:
	if ok:
		print("  PASS  ", label)
	else:
		failures += 1
		print("  FAIL  ", label, "  ", extra)

func _initialize() -> void:
	await process_frame
	var CAM = root.get_node("CameraManager")
	var SM = root.get_node("SessionManager")
	var STU = root.get_node("StudentManager")
	var SC = root.get_node("ScoreManager")

	print("== auto-launched Python bridge over UDP")
	check("Godot is listening on UDP 9999", CAM.udp.is_bound(), CAM.listen_error)
	check("bridge script found", CAM.find_bridge_script() != "", CAM.find_bridge_script())
	var problem = CAM.launch_bridge(true)
	check("launch_bridge succeeds", problem == "", problem)
	check("process is running", CAM.is_bridge_running())

	var waited = 0
	while not CAM.connected and waited < 400:
		await create_timer(0.02).timeout
		waited += 1
	check("heartbeat received -> connected", CAM.connected)
	check("status says simulated, both cameras true", CAM.bridge_simulated and CAM.all_cameras_ok())

	STU.students.clear()
	for i in range(1, 5):
		STU.students.append({"id": i, "name": "S%d" % i})
	SM.start_session()
	SM.open_round()
	var t = 0
	while t < 150:   # up to ~3 s for simulated cards to arrive
		await create_timer(0.02).timeout
		t += 1
		var any = false
		for id in SC.scores:
			if SC.scores[id]["answered"] > 0:
				any = true
		if any:
			break
	var answered = 0
	for id in SC.scores:
		answered += SC.scores[id]["answered"]
	check("answers from the Python process were scored", answered > 0, str(answered))
	var max_per_student = 0
	for id in SC.scores:
		max_per_student = max(max_per_student, SC.scores[id]["answered"])
	check("each student locked at one answer", max_per_student <= 1, str(max_per_student))
	SM.end_session()

	var pid = CAM.bridge_pid
	CAM.stop_bridge()
	await create_timer(0.5).timeout
	check("stop_bridge ends the process", not OS.is_process_running(pid))
	var lost = false
	var w2 = 0
	while CAM.connected and w2 < 400:
		await create_timer(0.02).timeout
		w2 += 1
	check("heartbeat timeout marks cameras disconnected", not CAM.connected)
	print("\nDONE failures=", failures)
	quit(1 if failures > 0 else 0)
