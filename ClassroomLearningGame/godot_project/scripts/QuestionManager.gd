extends Node
## Loads and validates the question file.
## Looks for user://questions.json first (teacher-editable), then res://data/questions.json.

const USER_PATH := "user://questions.json"
const DEFAULT_PATH := "res://data/questions.json"
const LETTERS := ["A", "B", "C", "D"]

var questions: Array = []
var last_error := ""

func load_questions() -> bool:
	questions.clear()
	last_error = ""
	var path: String = USER_PATH if FileAccess.file_exists(USER_PATH) else DEFAULT_PATH
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		last_error = "Unable to open %s" % path
		return false

	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK:
		last_error = "Invalid question JSON: %s" % json.get_error_message()
		return false
	if typeof(json.data) != TYPE_ARRAY:
		last_error = "Question data must be a JSON array."
		return false

	var problems := validate(json.data)
	if not problems.is_empty():
		last_error = "Question file problems:\n" + "\n".join(problems.slice(0, 5))
		return false
	if json.data.is_empty():
		last_error = "The question file has no questions."
		return false

	questions = json.data
	return true

## Returns a list of human-readable problems (empty list = valid).
func validate(data: Array) -> Array:
	var problems: Array = []
	var seen_ids := {}
	for i in data.size():
		var q = data[i]
		var label := "Question #%d" % (i + 1)
		if typeof(q) != TYPE_DICTIONARY:
			problems.append("%s is not an object." % label)
			continue
		if not q.has("id"):
			problems.append("%s has no id." % label)
		elif seen_ids.has(int(q["id"])):
			problems.append("%s repeats id %d." % [label, int(q["id"])])
		else:
			seen_ids[int(q["id"])] = true
		if str(q.get("question", "")).strip_edges() == "":
			problems.append("%s has no question text." % label)
		var choices = q.get("choices", null)
		var letters: Array = []
		if typeof(choices) != TYPE_DICTIONARY:
			problems.append("%s has no choices." % label)
		else:
			letters = letters_for(q)
			# choices must be A, B, (C, (D)) with no gaps, and at least two
			if letters.size() < 2 or letters != LETTERS.slice(0, letters.size()):
				problems.append("%s needs choices A and B, and C/D only in order (no gaps)." % label)
		if str(q.get("correct_answer", "")) not in letters:
			problems.append("%s: correct_answer must be one of its choices." % label)
	return problems

## Letters that actually have text for this question, e.g. ["A","B"] for true/false.
func letters_for(q: Dictionary) -> Array:
	var out: Array = []
	var choices = q.get("choices", {})
	if typeof(choices) != TYPE_DICTIONARY:
		return out
	for letter in LETTERS:
		if str(choices.get(letter, "")).strip_edges() != "":
			out.append(letter)
	return out

## Converts the dashboard's format ({text, options[], correct:index}) and validates it.
func set_from_server(server_questions: Array) -> bool:
	questions.clear()
	last_error = ""
	var converted: Array = []
	for i in server_questions.size():
		var sq = server_questions[i]
		var options: Array = sq.get("options", [])
		if options.size() > LETTERS.size():
			last_error = "Question #%d has more than 4 options." % (i + 1)
			return false
		var choices := {}
		for j in options.size():
			choices[LETTERS[j]] = str(options[j])
		var correct_index := int(sq.get("correct", 0))
		converted.append({
			"id": i + 1,
			"question": str(sq.get("text", "")),
			"choices": choices,
			"correct_answer": LETTERS[correct_index] if correct_index >= 0 and correct_index < LETTERS.size() else "",
		})
	var problems := validate(converted)
	if not problems.is_empty():
		last_error = "This quiz has a problem:\n" + "\n".join(problems.slice(0, 5))
		return false
	if converted.is_empty():
		last_error = "This quiz has no questions."
		return false
	questions = converted
	return true

func get_question(index: int) -> Dictionary:
	if index < 0 or index >= questions.size():
		return {}
	return questions[index]
