extends SceneTree
## Headless self-test:  godot --headless --path . -s res://tests/run_tests.gd
## Part 1 drives the managers directly. Part 2 runs the real QuizGame screen with a bot.

var failures = 0
var round_counter = 0
var SM
var STU
var QM
var SC
var CAM
var ANS
var LB

func check(label: String, ok: bool, extra: String = "") -> void:
	if ok:
		print("  PASS  ", label)
	else:
		failures += 1
		print("  FAIL  ", label, "  ", extra)

func _initialize() -> void:
	SM = root.get_node("SessionManager")
	STU = root.get_node("StudentManager")
	QM = root.get_node("QuestionManager")
	SC = root.get_node("ScoreManager")
	CAM = root.get_node("CameraManager")
	ANS = root.get_node("AnswerManager")
	LB = root.get_node("LeaderboardManager")
	await process_frame   # let autoloads finish _ready
	await _run()
	print("\nRESULT: ", "ALL PASSED" if failures == 0 else "%d FAILED" % failures)
	quit(1 if failures > 0 else 0)

func _key(code: int) -> InputEventKey:
	var event = InputEventKey.new()
	event.keycode = code
	event.pressed = true
	return event

func _make_students(n: int) -> void:
	STU.students.clear()
	for i in range(1, n + 1):
		STU.students.append({"id": i, "name": "Student %03d" % i})

# Bot policy: id%5==0 never answers, id%4==0 answers wrong, everyone else answers correctly.
func _bot_letter(student_id: int, correct_letter: String) -> String:
	if student_id % 5 == 0:
		return ""
	if student_id % 4 == 0:
		return "A" if correct_letter != "A" else "B"
	return correct_letter

func _expected(n: int, questions: int) -> Dictionary:
	var exp = {}
	for id in range(1, n + 1):
		if id % 5 == 0:
			exp[id] = {"score": 0, "correct": 0, "incorrect": 0, "no_response": questions}
		elif id % 4 == 0:
			exp[id] = {"score": 0, "correct": 0, "incorrect": questions, "no_response": 0}
		else:
			exp[id] = {"score": 10 * questions, "correct": questions, "incorrect": 0, "no_response": 0}
	return exp

func _compare_scores(n: int, questions: int, tag: String) -> void:
	var exp = _expected(n, questions)
	var ok = true
	var detail = ""
	for id in exp:
		var got: Dictionary = SC.scores[id]
		for key in exp[id]:
			if got[key] != exp[id][key]:
				ok = false
				detail += " id%d.%s got %s want %s;" % [id, key, got[key], exp[id][key]]
	check(tag + ": every student's score/correct/incorrect/no_response is right", ok, detail)

func _run() -> void:
	print("== Part 0: question validation")
	check("shipped questions.json loads", QM.load_questions(), QM.last_error)
	check("10 questions loaded", QM.questions.size() == 10)
	var bad = QM.validate([{"id": 1, "question": "x", "choices": {"A": "1", "B": "2", "C": "3"}, "correct_answer": "E"}])
	check("validator flags a correct_answer that is not a choice", bad.size() == 1, str(bad))
	check("2-choice (true/false) question is valid", QM.validate([{"id": 1, "question": "x", "choices": {"A": "True", "B": "False"}, "correct_answer": "B"}]).is_empty())
	check("choices with a gap (A,B,D) are rejected", QM.validate([{"id": 1, "question": "x", "choices": {"A": "1", "B": "2", "D": "4"}, "correct_answer": "A"}]).size() == 1)
	check("single choice rejected", QM.validate([{"id": 1, "question": "x", "choices": {"A": "1"}, "correct_answer": "A"}]).size() == 1)
	check("dashboard format converts", QM.set_from_server([{"text": "q?", "options": ["x", "y"], "correct": 1}]) and QM.questions[0]["correct_answer"] == "B" and QM.letters_for(QM.questions[0]) == ["A", "B"])
	check("dashboard format with 5 options rejected", not QM.set_from_server([{"text": "q?", "options": ["a", "b", "c", "d", "e"], "correct": 0}]))
	QM.load_questions()
	check("validator flags duplicate ids", QM.validate([
		{"id": 1, "question": "a", "choices": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "A"},
		{"id": 1, "question": "b", "choices": {"A": "1", "B": "2", "C": "3", "D": "4"}, "correct_answer": "A"}]).size() == 1)

	print("== Part 1: rotation + scoring, 10 students (groups of 4,4,2), no UI")
	_make_students(10)
	check("start_session succeeds", SM.start_session(), SM.last_error)
	check("3 groups: 4,4,2", SM.groups.size() == 3 and SM.groups[0].size() == 4 and SM.groups[2].size() == 2)
	var rounds = 0
	var order: Array = []
	var seen = {}     # student_id -> number of questions answered
	var zone_ok = true
	while SM.session_active:
		rounds += 1
		order.append([SM.current_question, SM.current_group])
		SM.open_round()
		var q: Dictionary = QM.get_question(SM.current_question)
		for zone in CAM.ZONE_IDS:
			var sid: int = CAM.get_student_from_zone(zone)
			if sid == -1:
				continue
			seen[sid] = seen.get(sid, 0) + 1
			var letter = _bot_letter(sid, q["correct_answer"])
			if letter != "":
				CAM.inject_answer(zone, letter)
				CAM.inject_answer(zone, "A" if letter != "A" else "B")   # second try must be ignored (locked)
		# the 2-student group must leave zones C2_L/C2_R empty
		if SM.groups[SM.current_group].size() == 2:
			zone_ok = zone_ok and CAM.get_student_from_zone("C2_L") == -1 and CAM.get_student_from_zone("C2_R") == -1
		SM.close_round()
		ANS.finalize_round()
		ANS.finalize_round()   # idempotent: must not double count no-responses
		SM.complete_round()
	check("30 rounds (3 groups x 10 questions)", rounds == 30, str(rounds))
	check("question-first order: Q0 G0,G1,G2 then Q1 ...", order[0] == [0, 0] and order[1] == [0, 1] and order[2] == [0, 2] and order[3] == [1, 0], str(order.slice(0, 4)))
	var all_ten = true
	for id in range(1, 11):
		all_ten = all_ten and seen.get(id, 0) == 10
	check("every student faced all 10 questions exactly once", all_ten, str(seen))
	check("empty zones stay empty for the small group", zone_ok)
	_compare_scores(10, 10, "part1")
	check("session saved a results file", SM.last_saved_path != "" and FileAccess.file_exists(SM.last_saved_path), SM.last_saved_path)

	print("== Part 1b: guards")
	_make_students(4)
	SM.start_session()
	var q0: Dictionary = QM.get_question(0)
	CAM.inject_answer("C1_L", q0["correct_answer"])
	check("answers ignored before the round opens", SC.scores[1]["score"] == 0)
	SM.open_round()
	CAM.inject_answer("C1_L", q0["correct_answer"], 0.1)
	check("low-confidence answer ignored", SC.scores[1]["score"] == 0)
	SM.paused = true
	CAM.inject_answer("C1_L", q0["correct_answer"])
	check("answers ignored while paused", SC.scores[1]["score"] == 0)
	SM.paused = false
	CAM.inject_answer("C9_X", "A")
	CAM.inject_answer("C1_L", "Z")
	check("unknown zone / bad letter ignored", SC.scores[1]["score"] == 0)
	CAM.inject_answer("C1_L", q0["correct_answer"])
	check("valid answer scores 10", SC.scores[1]["score"] == 10)
	SM.close_round()
	CAM.inject_answer("C1_R", q0["correct_answer"])
	check("answers ignored after the round closes", SC.scores[2]["score"] == 0)
	SM.end_session()
	check("end_session stops the session", not SM.session_active)

	print("== Part 1c: leaderboard ranking")
	_make_students(3)
	SM.start_session()
	SC.scores[1]["score"] = 30
	SC.scores[1]["correct"] = 3
	SC.scores[2]["score"] = 30
	SC.scores[2]["correct"] = 3
	SC.scores[3]["score"] = 10
	SC.scores[3]["correct"] = 1
	var ranked: Array = LB.get_ranked_students()
	check("ties share rank 1, next is rank 3", ranked[0]["rank"] == 1 and ranked[1]["rank"] == 1 and ranked[2]["rank"] == 3, str(ranked.map(func(r): return r["rank"])))
	SM.end_session()

	print("== Part 2: real QuizGame screen driven by a bot (10 students)")
	_make_students(10)
	SM.ready_seconds = 0.05
	SM.answer_seconds = 0.4
	SM.reveal_seconds = 0.05
	SM.round_started.connect(func(_g, _q): round_counter += 1)
	var game = load("res://scenes/QuizGame.tscn").instantiate()
	root.add_child(game)
	await process_frame
	check("QuizGame started a session", SM.session_active)
	check("students appear as animals with their names (group 1)", game.animals["C1_L"].name_label.text == "Student 001" and game.animals["C1_L"].visible, game.animals["C1_L"].name_label.text)

	var started = Time.get_ticks_msec()
	var paused_tested = false
	var rounds_ui = 0
	var last_key = ""
	while SM.session_active and Time.get_ticks_msec() - started < 90000:
		await process_frame
		var key = "%d-%d" % [SM.current_question, SM.current_group]
		if key != last_key:
			last_key = key
			rounds_ui += 1
		if SM.accepting_answers:
			if not paused_tested and rounds_ui == 5:
				paused_tested = true
				SM.paused = true
				var before: float = game.phase_left
				await create_timer(0.7).timeout   # longer than answer_seconds
				check("pause freezes the timer", is_equal_approx(game.phase_left, before) and SM.session_active and game.phase == game.Phase.ANSWERING)
				SM.paused = false
			var q: Dictionary = QM.get_question(SM.current_question)
			for zone in CAM.ZONE_IDS:
				var sid: int = CAM.get_student_from_zone(zone)
				if sid == -1 or ANS.has_answered(sid):
					continue
				var letter = _bot_letter(sid, q["correct_answer"])
				if letter != "":
					CAM.inject_answer(zone, letter)
	check("UI session finished on its own", not SM.session_active)
	check("UI ran 30 rounds", round_counter == 30, str(round_counter))
	_compare_scores(10, 10, "part2")
	await create_timer(0.3).timeout
	var cur = current_scene
	check("session end switched to the Leaderboard screen", cur != null and cur.name == "Leaderboard", str(cur))

	print("== Part 4: pause window, keyboard and developer keys on the new quiz screen")
	_make_students(4)
	SM.ready_seconds = 0.05
	SM.answer_seconds = 30.0
	SM.reveal_seconds = 0.05
	var g2 = load("res://scenes/QuizGame.tscn").instantiate()
	root.add_child(g2)
	await process_frame
	var t0 = Time.get_ticks_msec()
	while not SM.accepting_answers and Time.get_ticks_msec() - t0 < 5000:
		await process_frame
	check("round is open for answers", SM.accepting_answers)
	check("only the 4 essentials are on screen: no simulator, no counters, no banner", g2.get("sim_panel") == null and g2.get("banner") == null and g2.get("question_counter") == null)
	check("pause window starts hidden", not g2.pause_menu.visible and not SM.paused)
	g2._unhandled_input(_key(KEY_SPACE))
	check("Space pauses and shows the small window", SM.paused and g2.pause_menu.visible)
	CAM.inject_answer("C1_L", "A")
	check("answers are ignored while paused", not ANS.has_answered(1))
	g2._unhandled_input(_key(KEY_ESCAPE))
	check("Escape resumes", not SM.paused and not g2.pause_menu.visible)
	g2._unhandled_input(_key(KEY_ESCAPE))
	check("Escape pauses too", SM.paused and g2.pause_menu.visible)
	g2.pause_menu.resume_pressed.emit()
	check("Resume button resumes", not SM.paused and not g2.pause_menu.visible)
	g2._unhandled_input(_key(KEY_B))
	check("developer key B answers for the first student", ANS.has_answered(1) and not ANS.has_answered(2))
	g2._unhandled_input(_key(KEY_R))
	check("developer key R answers for everyone left", ANS.has_answered(2) and ANS.has_answered(3) and ANS.has_answered(4))
	await process_frame
	check("everyone answered -> reveal starts", g2.phase == g2.Phase.REVEAL)
	var before_q = SM.current_question
	g2._unhandled_input(_key(KEY_SPACE))
	g2.pause_menu.skip_pressed.emit()
	await process_frame
	check("Skip question moves to the next question and unpauses", SM.current_question == before_q + 1 and not SM.paused and not g2.pause_menu.visible, str(SM.current_question))
	g2._unhandled_input(_key(KEY_SPACE))
	g2.pause_menu.end_confirmed.emit()
	check("End session (after the confirmation step) ends it", not SM.session_active and not SM.paused)
	await create_timer(0.2).timeout

	print("== Part 4b: exported-build behavior")
	var UI = load("res://scripts/ui/UI.gd")
	UI.preview_exported = true
	check("exported build is not a developer build", not UI.is_dev_build())
	var menu = load("res://scenes/MainMenu.tscn").instantiate()
	root.add_child(menu)
	await process_frame
	check("offline practice is NOT on the main menu in an exported build", menu.students_label == null and menu.questions_label == null)
	menu.queue_free()
	await process_frame
	UI.preview_exported = false
	menu = load("res://scenes/MainMenu.tscn").instantiate()
	root.add_child(menu)
	await process_frame
	check("offline practice IS available when running from the editor", menu.students_label != null)
	menu.queue_free()
	await process_frame

	print("== Part 4c: voice-over system")
	var VO = root.get_node("VoiceOver")
	check("every voice line is currently missing a recording", VO.list_missing().size() == VO.LINES.size())
	VO.play_sequence(["vo_get_ready", "vo_answer_a", "vo_does_not_exist"])
	check("missing recordings are skipped silently (no crash, nothing playing)", not VO.busy())
	var source = FileAccess.get_file_as_string("res://scripts/ui/QuizGame.gd")
	var rx = RegEx.new()
	rx.compile("\"(vo_[a-z_]+)\"")
	var unknown = []
	for m in rx.search_all(source):
		var id = m.get_string(1)
		if id != "vo_answer_" and not VO.LINES.has(id):
			unknown.append(id)
	check("every voice line the quiz screen uses is in the script list", unknown.is_empty(), str(unknown))
	for letter in ["a", "b", "c", "d"]:
		check("script exists for the answer reveal: vo_answer_" + letter, VO.LINES.has("vo_answer_" + letter))

	print("== Part 3: other screens build without errors")
	for scene in ["MainMenu", "StudentRegistration", "Leaderboard"]:
		var node = load("res://scenes/%s.tscn" % scene).instantiate()
		root.add_child(node)
		await process_frame
		check(scene + " builds", node.get_child_count() > 0)
		node.queue_free()
		await process_frame
