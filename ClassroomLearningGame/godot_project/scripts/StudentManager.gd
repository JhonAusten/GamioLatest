extends Node
## Holds the class roster. Saved to user://students.json so edits survive restarts
## (res:// is read-only in an exported game). Falls back to res://data/students.json.

signal students_changed

const USER_PATH := "user://students.json"
const DEFAULT_PATH := "res://data/students.json"

var students: Array = []
var source := "local"   # "local" (saved to disk) or "server" (this session only, never saved)

func _ready() -> void:
	load_students()

func load_students() -> void:
	source = "local"
	students.clear()
	var path: String = USER_PATH if FileAccess.file_exists(USER_PATH) else DEFAULT_PATH
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return
	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK or typeof(json.data) != TYPE_ARRAY:
		push_warning("Could not read %s" % path)
		return
	for entry in json.data:
		if typeof(entry) == TYPE_DICTIONARY and entry.has("id") and entry.has("name"):
			add_student(int(entry["id"]), str(entry["name"]), false)
	students_changed.emit()

func save_students() -> void:
	if source != "local":
		return   # never overwrite the local roster with a server session
	var file := FileAccess.open(USER_PATH, FileAccess.WRITE)
	if file == null:
		push_error("Unable to save students.")
		return
	file.store_string(JSON.stringify(students, "  "))

## Roster downloaded for a session code. Held in memory only.
func load_from_server(list: Array) -> void:
	source = "server"
	students.clear()
	for entry in list:
		students.append({"id": int(entry["id"]), "name": str(entry["name"])})
	students_changed.emit()

func next_id() -> int:
	var highest := 0
	for student in students:
		highest = maxi(highest, int(student["id"]))
	return highest + 1

func add_student(student_id: int, student_name: String, save: bool = true) -> bool:
	student_name = student_name.strip_edges()
	if student_name == "":
		return false
	for student in students:
		if student["id"] == student_id:
			push_warning("Duplicate student ID: %s" % student_id)
			return false
	students.append({"id": student_id, "name": student_name})
	if save:
		save_students()
		students_changed.emit()
	return true

func remove_student(student_id: int) -> void:
	for i in students.size():
		if students[i]["id"] == student_id:
			students.remove_at(i)
			break
	save_students()
	students_changed.emit()

func clear_all() -> void:
	students.clear()
	save_students()
	students_changed.emit()

func get_student(student_id: int) -> Dictionary:
	for student in students:
		if student["id"] == student_id:
			return student
	return {}

func get_all_students() -> Array:
	return students
