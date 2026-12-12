extends Node
## Godot is the authority on answers: it validates camera events, locks each
## student's first answer per round, and scores them.

signal student_answered(student_id: int, answer: String, correct: bool)
signal all_students_answered

const MIN_CONFIDENCE := 0.25

var submitted_answers: Dictionary = {}   # student_id -> {answer, correct}
var expected_answers := 0
var _finalized := false

func _ready() -> void:
	# Connected exactly once, here. CameraManager is an earlier autoload.
	CameraManager.answer_detected.connect(register_camera_answer)

func reset_round() -> void:
	submitted_answers.clear()
	_finalized = false
	var group: Array = SessionManager.groups[SessionManager.current_group]
	expected_answers = group.size()

func register_camera_answer(data: Dictionary) -> void:
	if not SessionManager.accepting_answers or SessionManager.paused or _finalized:
		return
	if float(data.get("confidence", 0.0)) < MIN_CONFIDENCE:
		return

	var zone_id := str(data.get("zone_id", ""))
	var student_id := CameraManager.get_student_from_zone(zone_id)
	if student_id == -1 or submitted_answers.has(student_id):
		return   # empty zone, or this student's answer is already locked

	var question := QuestionManager.get_question(SessionManager.current_question)
	if question.is_empty():
		return
	var answer := str(data.get("answer", ""))
	if answer not in QuestionManager.letters_for(question):
		return   # not A-D, or a letter this question does not have

	var correct := answer == str(question["correct_answer"])
	submitted_answers[student_id] = {"answer": answer, "correct": correct}

	if correct:
		ScoreManager.add_points(student_id)
	else:
		ScoreManager.record_incorrect(student_id)

	if SessionManager.online:
		GameApi.post_answer(student_id, correct)

	student_answered.emit(student_id, answer, correct)
	if submitted_answers.size() >= expected_answers:
		all_students_answered.emit()

func has_answered(student_id: int) -> bool:
	return submitted_answers.has(student_id)

## Ends the round: anyone who did not answer becomes "no response".
## Safe to call more than once. Returns student_id -> {answer, correct, no_response}.
func finalize_round() -> Dictionary:
	var results := {}
	var group: Array = SessionManager.groups[SessionManager.current_group]
	for student in group:
		var student_id: int = student["id"]
		if submitted_answers.has(student_id):
			var entry: Dictionary = submitted_answers[student_id]
			results[student_id] = {"answer": entry["answer"], "correct": entry["correct"], "no_response": false}
		else:
			if not _finalized:
				ScoreManager.record_no_response(student_id)
			results[student_id] = {"answer": "", "correct": false, "no_response": true}
	_finalized = true
	return results
