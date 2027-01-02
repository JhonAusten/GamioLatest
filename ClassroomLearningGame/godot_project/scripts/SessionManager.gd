extends Node
## Question-first rotation: every group answers question 1, then every group
## answers question 2, and so on. The last group may be smaller than four.

signal round_started(group_number: int, question_number: int)
signal round_completed
signal session_completed(finished_normally: bool)

const RESULTS_DIR := "user://results"
const PAUSED_DIR := "user://paused"
var menu_note := ""            # shown on the main menu after "Save and quit"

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
	questions_per_turn = clampi(int(settings.get("questions_per_turn", 1)), 1, 100)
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
	var saved := _load_saved_game()
	if not saved.is_empty():
		_apply_saved_game(saved)
	start_round()
	var answers: Dictionary = saved.get("answers", {})
	for key in answers:   # these students already answered the interrupted question
		AnswerManager.submitted_answers[int(key)] = answers[key]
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
	if online and FileAccess.file_exists(_saved_game_path()):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(_saved_game_path()))
	if online:
		_post_results(finished_normally)
		GameApi.post_end()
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

# ------------------------------------------------------------ save and quit
func _saved_game_path() -> String:
	return "%s/%s.json" % [PAUSED_DIR, session_code]

## Saves the game so the same session code can continue it later. Returns true when saved.
func save_and_quit() -> bool:
	if not session_active or not online:
		return false
	# If the answer is already being shown, that turn is over: move on before saving.
	if round_in_progress and AnswerManager._finalized:
		round_in_progress = false
		_advance()
		if current_question >= total_questions:
			finish_session(true)
			return false
	var interrupted := round_in_progress

	var roster: Array = []
	var turn_status: Array = []
	var waiting: Array = []
	var cut_off: Array = []
	for g in groups.size():
		for student in groups[g]:
			roster.append(student["id"])
			var s: Dictionary = ScoreManager.scores[student["id"]]
			var status := "no turn yet"
			if g == current_group and (interrupted or current_question > block_start):
				status = "interrupted"
				cut_off.append(student["name"])
			elif s["correct"] + s["incorrect"] + s["no_response"] > 0:
				status = "had a turn"
			else:
				waiting.append(student["name"])
			turn_status.append({"name": student["name"], "status": status})

	var data := {
		"session_code": session_code,
		"session_id": session_id,
		"saved_at": Time.get_datetime_string_from_system(),
		"total_questions": total_questions,
		"roster": roster,
		"current_group": current_group,
		"current_question": current_question,
		"block_start": block_start,
		"skipped": skipped.keys(),
		"scores": ScoreManager.scores,
		"answers": AnswerManager.submitted_answers if interrupted else {},
		"turn_status": turn_status,
	}
	var text := JSON.stringify(data, "  ")
	for dir in [PAUSED_DIR, RESULTS_DIR]:
		DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(dir))
	var file := FileAccess.open(_saved_game_path(), FileAccess.WRITE)
	if file == null:
		return false
	file.store_string(text)
	file.close()
	var record := FileAccess.open("%s/%s_paused.json" % [RESULTS_DIR, session_id], FileAccess.WRITE)
	if record != null:   # a copy that stays after the game is finished
		record.store_string(text)

	session_active = false
	round_in_progress = false
	accepting_answers = false
	CameraManager.shutdown_cameras()
	menu_note = "Game saved. To continue, join with code %s.\nTurn interrupted: %s\nNo turn yet: %s" % [
		session_code,
		", ".join(cut_off) if not cut_off.is_empty() else "none",
		", ".join(waiting) if not waiting.is_empty() else "none"]
	return true

## The saved game for this code, or {} if there is none or the class or quiz has changed.
func _load_saved_game() -> Dictionary:
	if not online or not FileAccess.file_exists(_saved_game_path()):
		return {}
	var data = JSON.parse_string(FileAccess.get_file_as_string(_saved_game_path()))
	if typeof(data) != TYPE_DICTIONARY or int(data.get("total_questions", -1)) != total_questions:
		return {}
	var ids: Array = []
	for group in groups:
		for student in group:
			ids.append(int(student["id"]))
	var saved_ids: Array = []
	for id in data.get("roster", []):
		saved_ids.append(int(id))
	return data if ids == saved_ids else {}

func _apply_saved_game(data: Dictionary) -> void:
	session_id = str(data["session_id"])
	current_group = int(data["current_group"])
	current_question = int(data["current_question"])
	block_start = int(data["block_start"])
	for q in data["skipped"]:
		skipped[int(q)] = true
	for key in data["scores"]:
		var stats: Dictionary = ScoreManager.scores[int(key)]
		for field in ["score", "correct", "incorrect", "no_response", "answered"]:
			stats[field] = int(data["scores"][key][field])
