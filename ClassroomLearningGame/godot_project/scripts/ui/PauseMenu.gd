extends Control
## The small window the teacher sees after pressing Escape or Space:
## Resume, Skip question, End session (with a confirmation step).

const UI = preload("res://scripts/ui/UI.gd")

signal resume_pressed
signal skip_pressed
signal end_confirmed
signal save_pressed

var info_label: Label
var reason_label: Label
var main_buttons: VBoxContainer
var confirm_box: VBoxContainer
var resume_button: Button
var save_button: Button

func _init() -> void:
	visible = false
	mouse_filter = Control.MOUSE_FILTER_STOP

func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var dim := ColorRect.new()
	dim.color = Color(0.05, 0.12, 0.02, 0.55)
	add_child(dim)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var center := CenterContainer.new()
	add_child(center)
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var window := UI.panel(Color.WHITE, 28)
	window.custom_minimum_size = Vector2(440, 0)
	center.add_child(window)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 12)
	window.add_child(column)

	var heading := UI.label("Paused", 40, UI.GREEN, true)
	heading.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(heading)
	info_label = UI.label("", 17, UI.MUTED)
	info_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(info_label)
	reason_label = UI.label("", 17, UI.RED, true)
	reason_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	reason_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	column.add_child(reason_label)

	main_buttons = VBoxContainer.new()
	main_buttons.add_theme_constant_override("separation", 10)
	column.add_child(main_buttons)
	resume_button = UI.button("Resume", true, Vector2(0, 54))
	resume_button.pressed.connect(func(): resume_pressed.emit())
	main_buttons.add_child(resume_button)
	var skip_button := UI.button("Skip question", false, Vector2(0, 48))
	skip_button.pressed.connect(func(): skip_pressed.emit())
	main_buttons.add_child(skip_button)
	save_button = UI.button("Save and quit", false, Vector2(0, 48))
	save_button.pressed.connect(func(): save_pressed.emit())
	main_buttons.add_child(save_button)
	var end_button := UI.button("End session", false, Vector2(0, 48))
	end_button.add_theme_color_override("font_color", UI.RED)
	end_button.add_theme_color_override("font_hover_color", UI.RED)
	end_button.pressed.connect(_ask_to_confirm)
	main_buttons.add_child(end_button)

	confirm_box = VBoxContainer.new()
	confirm_box.add_theme_constant_override("separation", 10)
	confirm_box.visible = false
	column.add_child(confirm_box)
	var ask := UI.label("End the session now?\nResults so far are saved.", 19, UI.TEXT, true)
	ask.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	confirm_box.add_child(ask)
	var keep := UI.button("No, keep playing", true, Vector2(0, 50))
	keep.pressed.connect(_show_main)
	confirm_box.add_child(keep)
	var yes := UI.button("Yes, end session", false, Vector2(0, 46))
	yes.add_theme_color_override("font_color", UI.RED)
	yes.add_theme_color_override("font_hover_color", UI.RED)
	yes.pressed.connect(func(): end_confirmed.emit())
	confirm_box.add_child(yes)

func open(info_text: String, reason: String = "") -> void:
	info_label.text = info_text
	save_button.visible = SessionManager.online
	reason_label.text = reason
	reason_label.visible = reason != ""
	_show_main()
	visible = true
	resume_button.grab_focus()

func close() -> void:
	visible = false

func _show_main() -> void:
	main_buttons.visible = true
	confirm_box.visible = false
	resume_button.grab_focus()

func _ask_to_confirm() -> void:
	main_buttons.visible = false
	confirm_box.visible = true
	(confirm_box.get_child(1) as Button).grab_focus()   # "No, keep playing" is the safe default
