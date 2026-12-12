extends Node
## 10 points per correct answer, 0 for wrong or no answer.
## "No response" is tracked separately from "incorrect".

const POINTS_PER_CORRECT := 10

var scores: Dictionary = {}   # student_id -> stats

func initialize_students(students: Array) -> void:
	scores.clear()
	for student in students:
		scores[student["id"]] = {
			"name": student["name"],
			"score": 0,
			"correct": 0,
			"incorrect": 0,
			"no_response": 0,
			"answered": 0,
		}

func add_points(student_id: int, points: int = POINTS_PER_CORRECT) -> void:
	if not scores.has(student_id):
		return
	scores[student_id]["score"] += points
	scores[student_id]["correct"] += 1
	scores[student_id]["answered"] += 1

func record_incorrect(student_id: int) -> void:
	if not scores.has(student_id):
		return
	scores[student_id]["incorrect"] += 1
	scores[student_id]["answered"] += 1

func record_no_response(student_id: int) -> void:
	if not scores.has(student_id):
		return
	scores[student_id]["no_response"] += 1

func get_scores() -> Dictionary:
	return scores

func has_data() -> bool:
	return not scores.is_empty()
