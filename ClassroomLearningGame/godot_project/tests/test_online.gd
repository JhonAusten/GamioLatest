extends SceneTree
## Needs tests/mock_dashboard.py running on port 8765 (run_all_tests.sh does this).

var failures = 0
func check(label: String, ok: bool, extra: String = "") -> void:
	if ok:
		print("  PASS  ", label)
	else:
		failures += 1
		print("  FAIL  ", label, "  ", extra)

func _initialize() -> void:
	await process_frame
	var SM = root.get_node("SessionManager")
	var QM = root.get_node("QuestionManager")
	var STU = root.get_node("StudentManager")
	var CAM = root.get_node("CameraManager")
	var ANS = root.get_node("AnswerManager")
	var API = root.get_node("GameApi")
	var SC = root.get_node("ScoreManager")

	print("== online session against the mock dashboard")
	var err = await SM.join_online("badcode", "http://127.0.0.1:8765")
	check("unknown code gives the server's message", err == "Session not found or inactive", err)
	err = await SM.join_online("abc123", "http://127.0.0.1:1")
	check("unreachable server gives a clear message", err.begins_with("Cannot reach the dashboard"), err)
	err = await SM.join_online("  abc123 ", "http://127.0.0.1:8765/")
	check("valid code (any case, trimmed, trailing slash) joins", err == "", err)
	check("6 students, source=server", STU.students.size() == 6 and STU.source == "server")
	check("3 questions; the true/false one has 2 letters", QM.questions.size() == 3 and QM.letters_for(QM.questions[1]) == ["A", "B"])
	check("subject taken from the quiz title", SM.subject == "Shapes")
	STU.save_students()
	check("server roster is never written to the local file", not FileAccess.file_exists("user://students.json") or "Pupil" not in FileAccess.get_file_as_string("user://students.json"))

	check("session starts", SM.start_session(), SM.last_error)
	check("2 groups (4 + 2)", SM.groups.size() == 2 and SM.groups[1].size() == 2)
	# Everyone answers correctly except student 103 (wrong) and student 106 (silent).
	var asked := 0
	while SM.session_active:
		SM.open_round()
		var q: Dictionary = QM.get_question(SM.current_question)
		for zone in CAM.ZONE_IDS:
			var sid: int = CAM.get_student_from_zone(zone)
			if sid == -1 or sid == 106:
				continue
			var letter: String = q["correct_answer"]
			if sid == 103:
				letter = "A" if letter != "A" else "B"
			CAM.inject_answer(zone, letter)
			CAM.inject_answer(zone, "B")      # duplicate, must not be posted
		# a letter this question does not have must be ignored (true/false has only A and B)
		if SM.current_question == 1:
			CAM.inject_answer(CAM.ZONE_IDS[0], "D")
		SM.close_round()
		root.get_node("AnswerManager").finalize_round()
		SM.complete_round()
		asked += 1
	check("6 rounds ran", asked == 6, str(asked))

	var waited := 0
	while API.pending > 0 and waited < 300:
		await process_frame
		waited += 1
	check("all requests completed without failures", API.pending == 0 and API.failures == 0, "%d pending, %d failed: %s" % [API.pending, API.failures, API.last_error])
	check("posts counted: 15 answers + 6 finishes", API.sent == 21, str(API.sent))
	print("\nDONE failures=", failures)
	quit(1 if failures > 0 else 0)
