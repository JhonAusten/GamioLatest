extends Control

const UI = preload("res://scripts/ui/UI.gd")

var server_input: LineEdit
var code_input: LineEdit
var join_button: Button
var status_label: Label
var students_label: Label
var questions_label: Label
var camera_label: Label
var bridge_button: Button
var results_button: Button
var _auto_code := ""     # the last session code this menu found by itself
var _joining := false

func _ready() -> void:
	# Coming back to the menu always returns to local (offline) data.
	SessionManager.use_offline()

	UI.background(self, 0.7)
	var scroll := ScrollContainer.new()
	add_child(scroll)
	scroll.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	var center := CenterContainer.new()
	center.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	center.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.add_child(center)

	var column := VBoxContainer.new()
	column.custom_minimum_size = Vector2(580, 0)
	column.add_theme_constant_override("separation", 12)
	center.add_child(column)

	var title := UI.title("Classroom Learning Game", 54)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(title)
	var subtitle := UI.title("Group quiz with answer cards", 24, 9)
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(subtitle)

	# ---- dashboard session
	var online_panel := UI.panel()
	column.add_child(online_panel)
	var online_col := VBoxContainer.new()
	online_col.add_theme_constant_override("separation", 8)
	online_panel.add_child(online_col)
	online_col.add_child(UI.label("Play a dashboard session", 22, UI.GREEN, true))
	server_input = UI.line_edit("Dashboard address")
	server_input.text = GameApi.base_url
	online_col.add_child(server_input)
	var code_row := HBoxContainer.new()
	code_row.add_theme_constant_override("separation", 8)
	online_col.add_child(code_row)
	code_input = UI.line_edit("Session code, e.g. K7P2QX")
	code_input.max_length = 8
	code_input.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	code_input.custom_minimum_size = Vector2(0, 52)
	code_input.add_theme_font_size_override("font_size", 24)
	code_input.text_submitted.connect(func(_t): _on_join_pressed())
	code_row.add_child(code_input)
	join_button = UI.button("Join and start", true, Vector2(180, 52))
	join_button.pressed.connect(_on_join_pressed)
	code_row.add_child(join_button)
	status_label = UI.label("", 15, UI.RED, true)
	status_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	status_label.visible = false
	online_col.add_child(status_label)

	# ---- cameras
	var cam_panel := UI.panel()
	column.add_child(cam_panel)
	var cam_col := VBoxContainer.new()
	cam_col.add_theme_constant_override("separation", 8)
	cam_panel.add_child(cam_col)
	cam_col.add_child(UI.label("Cameras", 22, UI.GREEN, true))
	camera_label = UI.label("", 16)
	camera_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	cam_col.add_child(camera_label)
	bridge_button = UI.button("Start camera program", false, Vector2(0, 44))
	bridge_button.pressed.connect(_on_bridge_pressed)
	cam_col.add_child(bridge_button)

	# ---- offline practice: developer tool, hidden in an exported game
	if UI.is_dev_build():
		var offline_panel := UI.panel(Color("#FFF8DC"))
		column.add_child(offline_panel)
		var off_col := VBoxContainer.new()
		off_col.add_theme_constant_override("separation", 8)
		offline_panel.add_child(off_col)
		off_col.add_child(UI.label("Offline practice (editor only, hidden in the exported game)", 18, UI.AMBER, true))
		students_label = UI.label("", 15)
		questions_label = UI.label("", 15)
		questions_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		off_col.add_child(students_label)
		off_col.add_child(questions_label)
		var off_row := HBoxContainer.new()
		off_row.add_theme_constant_override("separation", 8)
		off_col.add_child(off_row)
		var offline_start := UI.button("Start offline session", false, Vector2(0, 42))
		offline_start.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		offline_start.pressed.connect(_on_offline_start_pressed)
		off_row.add_child(offline_start)
		var students_button := UI.button("Manage local students", false, Vector2(0, 42))
		students_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		students_button.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/StudentRegistration.tscn"))
		off_row.add_child(students_button)

	var bottom := HBoxContainer.new()
	bottom.add_theme_constant_override("separation", 8)
	column.add_child(bottom)
	results_button = UI.button("View last results", false, Vector2(0, 44))
	results_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	results_button.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/Leaderboard.tscn"))
	bottom.add_child(results_button)
	var quit_button := UI.button("Quit", false, Vector2(0, 44))
	quit_button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	quit_button.pressed.connect(func(): get_tree().quit())
	bottom.add_child(quit_button)

	CameraManager.connection_changed.connect(_on_connection_changed)
	_refresh()
	_find_latest_session()
	var poll := Timer.new()          # look for a newly started session every 3 seconds
	poll.wait_time = 3.0
	poll.timeout.connect(_find_latest_session)
	add_child(poll)
	poll.start()

func _exit_tree() -> void:
	if CameraManager.connection_changed.is_connected(_on_connection_changed):
		CameraManager.connection_changed.disconnect(_on_connection_changed)

func _process(_delta: float) -> void:
	_update_camera_text()   # camera health changes every second

## Finds the session the teacher just started on the dashboard, so the code is never typed or pasted.
func _find_latest_session() -> void:
	if _joining:
		return
	var latest: Dictionary = await GameApi.latest_session()
	if not is_inside_tree() or _joining or latest.has("_error") or not latest.has("code"):
		return
	var code := str(latest["code"])
	if code == _auto_code:
		return                       # nothing new
	var typed := code_input.text.strip_edges()
	if typed == "" or typed == _auto_code:   # never overwrite a code someone typed
		code_input.text = code
		join_button.grab_focus()
	_auto_code = code
	status_label.add_theme_color_override("font_color", UI.GREEN)
	status_label.text = "Session found: %s - %s. Press \"Join and start\"." % [
		str(latest.get("class_name", "")), str(latest.get("quiz_title", ""))]
	status_label.visible = true
	
func _refresh() -> void:
	if students_label != null:
		var count := StudentManager.students.size()
		var groups := ceili(count / 4.0)
		students_label.text = "Local students: %d  (%d group%s of up to 4)" % [count, groups, "" if groups == 1 else "s"]
		if QuestionManager.questions.is_empty():
			questions_label.text = "Questions: " + (QuestionManager.last_error if QuestionManager.last_error != "" else "none")
			questions_label.add_theme_color_override("font_color", UI.RED)
		else:
			questions_label.text = "Local questions: %d" % QuestionManager.questions.size()
			questions_label.add_theme_color_override("font_color", UI.TEXT)
	results_button.disabled = not ScoreManager.has_data()
	_update_camera_text()

func _update_camera_text() -> void:
	if CameraManager.connected:
		var parts: Array = []
		for key in CameraManager.camera_status:
			parts.append("Camera %s: %s" % [key, "OK" if CameraManager.camera_status[key] else "NO PICTURE"])
		var prefix := "Camera program running (SIMULATED)" if CameraManager.bridge_simulated else "Camera program running"
		camera_label.text = prefix + ("  -  " + "   ".join(parts) if not parts.is_empty() else "")
		var good := CameraManager.all_cameras_ok() or CameraManager.bridge_simulated
		camera_label.add_theme_color_override("font_color", UI.GREEN if good else UI.AMBER)
		bridge_button.text = "Stop camera program"
		bridge_button.disabled = false
	elif CameraManager.is_bridge_running():
		camera_label.text = "Camera program starting..."
		camera_label.add_theme_color_override("font_color", UI.MUTED)
		bridge_button.text = "Stop camera program"
		bridge_button.disabled = false
	else:
		camera_label.text = "Camera program not running."
		if UI.is_dev_build():
			camera_label.text += " (editor: answer with the A, B, C, D keys)"
		camera_label.add_theme_color_override("font_color", UI.MUTED)
		bridge_button.text = "Start camera program"
		bridge_button.disabled = false

func _on_connection_changed(_is_connected: bool) -> void:
	_update_camera_text()

func _on_bridge_pressed() -> void:
	if CameraManager.is_bridge_running():
		CameraManager.stop_bridge()
		CameraManager.connected = false
		CameraManager.camera_status.clear()
		return
	var problem := CameraManager.launch_bridge(false)
	if problem != "":
		_show_error(problem)

func _show_error(message: String) -> void:
	status_label.add_theme_color_override("font_color", UI.RED)
	status_label.text = message
	status_label.visible = message != ""

func _on_join_pressed() -> void:
	_show_error("")
	_joining = true
	join_button.disabled = true
	status_label.add_theme_color_override("font_color", UI.MUTED)
	status_label.text = "Connecting to the dashboard..."
	status_label.visible = true
	var problem: String = await SessionManager.join_online(code_input.text, server_input.text)
	if not is_inside_tree():
		return
	join_button.disabled = false
	_joining = false
	if problem != "":
		_show_error(problem)
		return
	get_tree().change_scene_to_file("res://scenes/QuizGame.tscn")

func _on_offline_start_pressed() -> void:
	var problem := SessionManager.check_ready()
	if problem != "":
		_show_error(problem)
		return
	get_tree().change_scene_to_file("res://scenes/QuizGame.tscn")
