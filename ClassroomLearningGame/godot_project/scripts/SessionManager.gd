extends Node
## Question-first rotation: every group answers question 1, then every group
## answers question 2, and so on. The last group may be smaller than four.

signal round_started(group_number: int, question_number: int)
signal round_completed
signal session_completed(finished_normally: bool)

const RESULTS_DIR := "user://results"

var groups: Array = []
var current_group := 0
var current_question := 0
var group_size := 4
var questions_per_turn := 1   # questions one group answers in a row before the next group comes up
var block_start := 0          # first question of the block the groups are working through
var skipped := {}             # questions the teacher skipped (skipped for every group)
var total_questions := 0
var subject := "Quiz"
var session_id := ""

var online := false              # true when playing a session downloaded from the dashboard
var session_code := ""
var last_session_online := false
var session_active := false
var round_in_progress := false   # a question is on screen
var accepting_answers := false   # cards count right now
var paused := false

var last_error := ""
var last_saved_path := ""

# Timing (seconds). The short "get ready" gap lets students lower old cards.
var ready_seconds := 2.0
var answer_seconds := 15.0
var reveal_seconds := 3.5

## Returns "" when a session can start, otherwise a message for the teacher.
func check_ready() -> String:
	if StudentManager.students.is_empty():
		return "There are no students to play. Add students first." if not online else "This session has no students."
	if online:
		if QuestionManager.questions.is_empty():
			return "This session has no questions."
	elif not QuestionManager.load_questions():
		return QuestionManager.last_error
	return ""

## Back to local JSON mode (students.json / questions.json).
func use_offline() -> void:
	online = false
	session_code = ""
	questions_per_turn = 1
	answer_seconds = 15.0
	StudentManager.load_students()
	QuestionManager.load_questions()

## Downloads roster + quiz for a session code. Returns "" on success or an error message.
func join_online(code: String, server_url: String) -> String:
	code = code.strip_edges().to_upper()
	if code == "":
		return "Enter the session code shown on the dashboard."
	GameApi.base_url = server_url.strip_edges().trim_suffix("/")
	var result: Dictionary = await GameApi.join_session(code)
	if not result.get("ok", false):
		return str(result.get("error", "Could not join the session."))
	if (result["students"] as Array).is_empty():
		return "That session has no students."
	StudentManager.load_from_server(result["students"])
	if not QuestionManager.set_from_server(result["questions"]):
		return QuestionManager.last_error
	subject = str(result.get("theme", "Quiz"))
	var settings: Dictionary = result.get("settings", {})
	answer_seconds = clampf(float(settings.get("answer_seconds", 15)), 5.0, 120.0)
	questions_per_turn = clampi(int(settings.get("questions_per_turn", 1)), 1, 10)
	online = true
	session_code = code
	GameApi.session_code = code
	return ""

func start_session() -> bool:
	last_error = check_ready()
	if last_error != "":
		push_error(last_error)
		return false

	total_questions = QuestionManager.questions.size()

	groups.clear()
	var list: Array = StudentManager.students
	var i := 0
	while i < list.size():
		groups.append(list.slice(i, mini(i + group_size, list.size())))
		i += group_size

	ScoreManager.initialize_students(list)
	GameApi.reset_stats()
	last_session_online = online
	session_id = "SESSION_" + Time.get_datetime_string_from_system().replace(":", "-").replace("T", "_")
	current_group = 0
	current_question = 0
	block_start = 0
	skipped.clear()
	paused = false
	session_active = true
	start_round()
	return true

func start_round() -> void:
	if not session_active:
		return
	if current_question >= total_questions:
		finish_session(true)
		return

	CameraManager.assign_students(groups[current_group])
	AnswerManager.reset_round()
	round_in_progress = true
	accepting_answers = false   # opens after the get-ready pause (open_round)
	round_started.emit(current_group + 1, current_question + 1)

func open_round() -> void:
	if round_in_progress:
		accepting_answers = true

func close_round() -> void:
	accepting_answers = false

func complete_round() -> void:
	if not round_in_progress:
		return
	round_in_progress = false
	accepting_answers = false
	round_completed.emit()
	_advance()
	start_round()

## Skipping a question skips it for every group.
func skip_question() -> void:
	if not session_active:
		return
	round_in_progress = false
	accepting_answers = false
	skipped[current_question] = true
	_advance()
	start_round()

## Next round: the same group keeps going until it has answered `questions_per_turn`
## questions, then the next group comes up. After the last group, the next block begins.
## With 1 question per turn this is exactly the old rotation.
func _advance() -> void:
	current_question += 1
	while true:
		var block_end := mini(block_start + questions_per_turn, total_questions)
		while current_question < block_end and skipped.has(current_question):
			current_question += 1
		if current_question < block_end:
			return
		current_group += 1
		current_question = block_start
		if current_group >= groups.size():
			current_group = 0
			block_start += questions_per_turn
			current_question = block_start
			if block_start >= total_questions:
				return   # start_round() ends the session

func end_session() -> void:
	if session_active:
		finish_session(false)

func finish_session(finished_normally: bool) -> void:
	session_active = false
	round_in_progress = false
	accepting_answers = false
	CameraManager.shutdown_cameras()   # the quiz is over: the cameras go off by themselves
	last_saved_path = save_results(finished_normally)
	if online:
		_post_results(finished_normally)
	session_completed.emit(finished_normally)

## Sends each student's accuracy to the dashboard. completed=false (session ended early)
## keeps the attempt but awards no badge. Students who never got a turn are skipped.
func _post_results(finished_normally: bool) -> void:
	for entry in LeaderboardManager.get_ranked_students():
		var turns: int = entry["correct"] + entry["incorrect"] + entry["no_response"]
		if turns == 0:
			continue
		GameApi.post_finish(int(entry["id"]), int(entry["accuracy"]), finished_normally)

func save_results(finished_normally: bool) -> String:
	var student_rows: Array = []
	for entry in LeaderboardManager.get_ranked_students():
		student_rows.append({
			"id": entry["id"],
			"name": entry["name"],
			"score": entry["score"],
			"correct": entry["correct"],
			"incorrect": entry["incorrect"],
			"no_response": entry["no_response"],
		})
	var data := {
		"session_id": session_id,
		"session_code": session_code,
		"subject": subject,
		"total_questions": total_questions,
		"finished_normally": finished_normally,
		"saved_at": Time.get_datetime_string_from_system(),
		"students": student_rows,
	}
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(RESULTS_DIR))
	var path := "%s/%s.json" % [RESULTS_DIR, session_id]
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("Unable to save session results.")
		return ""
	file.store_string(JSON.stringify(data, "  "))
	return path
