extends Control

const UI = preload("res://scripts/ui/UI.gd")

var name_input: LineEdit
var sample_count: SpinBox
var list_box: VBoxContainer
var summary_label: Label
var message_label: Label
var confirm_dialog: ConfirmationDialog

func _ready() -> void:
	UI.background(self, 0.8)
	var margin := UI.margin(self, 28)
	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 14)
	margin.add_child(root)

	var top := HBoxContainer.new()
	root.add_child(top)
	top.add_child(UI.title("Manage students", 46))
	top.add_child(UI.spacer())
	var back := UI.button("Back to menu")
	back.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/MainMenu.tscn"))
	top.add_child(back)

	var add_panel := UI.panel()
	root.add_child(add_panel)
	var add_column := VBoxContainer.new()
	add_column.add_theme_constant_override("separation", 10)
	add_panel.add_child(add_column)

	var add_row := HBoxContainer.new()
	add_row.add_theme_constant_override("separation", 10)
	add_column.add_child(add_row)
	name_input = UI.line_edit("Student name or number, e.g. Student 005")
	name_input.max_length = 40
	name_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_input.text_submitted.connect(func(_t): _on_add_pressed())
	add_row.add_child(name_input)
	var add_button := UI.button("Add student", true)
	add_button.pressed.connect(_on_add_pressed)
	add_row.add_child(add_button)

	var sample_row := HBoxContainer.new()
	sample_row.add_theme_constant_override("separation", 10)
	add_column.add_child(sample_row)
	sample_row.add_child(UI.label("Testing helper:", 15, UI.MUTED))
	sample_count = SpinBox.new()
	sample_count.min_value = 1
	sample_count.max_value = 40
	sample_count.value = 24
	sample_row.add_child(sample_count)
	var sample_button := UI.button("Add sample students", false, Vector2(0, 40))
	sample_button.pressed.connect(_on_sample_pressed)
	sample_row.add_child(sample_button)
	sample_row.add_child(UI.spacer())
	var clear_button := UI.button("Remove all", false, Vector2(0, 40))
	clear_button.pressed.connect(func(): confirm_dialog.popup_centered())
	sample_row.add_child(clear_button)

	message_label = UI.label("", 15, UI.RED, true)
	add_column.add_child(message_label)
	summary_label = UI.title("", 22, 8)
	root.add_child(summary_label)

	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	root.add_child(scroll)
	list_box = VBoxContainer.new()
	list_box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list_box.add_theme_constant_override("separation", 6)
	scroll.add_child(list_box)

	confirm_dialog = ConfirmationDialog.new()
	confirm_dialog.dialog_text = "Remove every student from the roster?"
	confirm_dialog.confirmed.connect(func(): StudentManager.clear_all())
	add_child(confirm_dialog)

	StudentManager.students_changed.connect(_rebuild)
	_rebuild()
	name_input.grab_focus()

func _exit_tree() -> void:
	if StudentManager.students_changed.is_connected(_rebuild):
		StudentManager.students_changed.disconnect(_rebuild)

func _on_add_pressed() -> void:
	var student_name := name_input.text.strip_edges()
	if student_name == "":
		message_label.text = "Type a name first."
		return
	message_label.text = ""
	StudentManager.add_student(StudentManager.next_id(), student_name)
	name_input.clear()
	name_input.grab_focus()

func _on_sample_pressed() -> void:
	for i in int(sample_count.value):
		var id := StudentManager.next_id()
		StudentManager.add_student(id, "Student %03d" % id, false)
	StudentManager.save_students()
	StudentManager.students_changed.emit()

func _rebuild() -> void:
	for child in list_box.get_children():
		child.queue_free()
	var count := StudentManager.students.size()
	var groups := ceili(count / 4.0)
	summary_label.text = "%d student%s  -  %d group%s of up to 4" % [
		count, "" if count == 1 else "s", groups, "" if groups == 1 else "s"]

	for student in StudentManager.students:
		var row := UI.panel(UI.CARD, 8)
		var line := HBoxContainer.new()
		row.add_child(line)
		line.add_child(UI.label("#%d" % student["id"], 15, UI.MUTED))
		var name_label := UI.label("   " + str(student["name"]), 18)
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		line.add_child(name_label)
		var remove := UI.button("Remove", false, Vector2(90, 34))
		var student_id: int = student["id"]
		remove.pressed.connect(func(): StudentManager.remove_student(student_id))
		line.add_child(remove)
		list_box.add_child(row)
