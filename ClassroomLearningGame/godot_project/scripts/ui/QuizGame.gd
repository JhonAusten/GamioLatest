extends Control
## The live quiz screen. Only four things are shown: the question, the choices,
## the students (as animals) and the time. Everything else is spoken (VoiceOver)
## or lives in the pause window (Escape or Space).
##
## Rounds run as a small state machine driven by _process:
##   READY (get ready, cards not counted) -> ANSWERING (timer runs)
##   -> REVEAL (correct answer shown) -> next round.
## No awaits, so pausing and leaving the screen are always safe.

const UI = preload("res://scripts/ui/UI.gd")
const StudentAnimal = preload("res://scripts/ui/StudentAnimal.gd")
const TimerRing = preload("res://scripts/ui/TimerRing.gd")
const PauseMenu = preload("res://scripts/ui/PauseMenu.gd")

enum Phase { IDLE, READY, ANSWERING, REVEAL }

const VO_WAIT_CAP := 10.0   # never wait longer than this for a voice line to finish
const DIMMED := Color(1, 1, 1, 0.55)

var phase: Phase = Phase.IDLE
var phase_left := 0.0
var current_letters: Array = []

var meadow: Control
var stage: HBoxContainer
var question_label: Label
var timer_ring: Control
var grid: GridContainer
var pause_menu: Control
var choice_panels: Dictionary = {}   # letter -> PanelContainer
var choice_texts: Dictionary = {}    # letter -> Label
var choice_checks: Dictionary = {}   # letter -> TextureRect
var animals: Dictionary = {}         # zone_id -> StudentAnimal

var _phase_elapsed := 0.0
var _low_played := false
var _cameras_were_live := false

func _ready() -> void:
	_build_ui()
	SessionManager.round_started.connect(_on_round_started)
	SessionManager.session_completed.connect(_on_session_completed)
	AnswerManager.student_answered.connect(_on_student_answered)
	AnswerManager.all_students_answered.connect(finish_answering)
	CameraManager.connection_changed.connect(_on_camera_connection_changed)
	resized.connect(_align_meadow)
	_cameras_were_live = CameraManager.connected and not CameraManager.bridge_simulated
	if UI.is_dev_build():
		var missing := VoiceOver.list_missing()
		if not missing.is_empty():
			print("Voice-over not recorded yet (%d): %s" % [missing.size(), ", ".join(missing)])
		print("Developer keys: press A, B, C or D to answer for the next student, R for random answers.")
	if not SessionManager.start_session():
		question_label.text = SessionManager.last_error
	for student_id in AnswerManager.submitted_answers:   # restored from a saved game
		_on_student_answered(student_id, "", false)

func _exit_tree() -> void:
	for pair in [
		[SessionManager.round_started, _on_round_started],
		[SessionManager.session_completed, _on_session_completed],
		[AnswerManager.student_answered, _on_student_answered],
		[AnswerManager.all_students_answered, finish_answering],
		[CameraManager.connection_changed, _on_camera_connection_changed],
	]:
		if pair[0].is_connected(pair[1]):
			pair[0].disconnect(pair[1])

# ------------------------------------------------------------------ building
func _build_ui() -> void:
	meadow = UI.background(self, 0.58)

	var layout := VBoxContainer.new()
	layout.add_theme_constant_override("separation", 0)
	add_child(layout)
	layout.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	# --- top: question + time
	var top := MarginContainer.new()
	top.add_theme_constant_override("margin_left", 28)
	top.add_theme_constant_override("margin_right", 28)
	top.add_theme_constant_override("margin_top", 18)
	layout.add_child(top)
	var top_row := HBoxContainer.new()
	top_row.add_theme_constant_override("separation", 18)
	top.add_child(top_row)
	var balance := Control.new()
	balance.custom_minimum_size = Vector2(112, 0)
	top_row.add_child(balance)
	var question_panel := UI.panel(Color(1, 1, 1, 0.96), 16)
	question_panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	question_panel.custom_minimum_size = Vector2(0, 112)
	top_row.add_child(question_panel)
	question_label = UI.label("", 38, UI.INK, true)
	question_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	question_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	question_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	question_label.add_theme_constant_override("line_spacing", -8)
	question_panel.add_child(question_label)
	timer_ring = TimerRing.new()
	top_row.add_child(timer_ring)

	# --- middle: the students
	var stage_margin := MarginContainer.new()
	stage_margin.size_flags_vertical = Control.SIZE_EXPAND_FILL
	stage_margin.add_theme_constant_override("margin_left", 28)
	stage_margin.add_theme_constant_override("margin_right", 28)
	stage_margin.add_theme_constant_override("margin_top", 6)
	stage_margin.add_theme_constant_override("margin_bottom", 4)
	layout.add_child(stage_margin)
	stage = HBoxContainer.new()
	stage.alignment = BoxContainer.ALIGNMENT_CENTER
	stage.add_theme_constant_override("separation", 20)
	stage_margin.add_child(stage)
	for zone_id in CameraManager.ZONE_IDS:
		var student := StudentAnimal.new()
		student.zone_id = zone_id
		stage.add_child(student)
		animals[zone_id] = student

	# --- bottom: the choices
	var band := PanelContainer.new()
	var band_style := UI.box(Color.WHITE, 0, Color(0, 0, 0, 0.06), 0, 0)
	band_style.corner_radius_top_left = 36
	band_style.corner_radius_top_right = 36
	band_style.border_width_top = 3
	band_style.content_margin_left = 26
	band_style.content_margin_right = 26
	band_style.content_margin_top = 20
	band_style.content_margin_bottom = 22
	band.add_theme_stylebox_override("panel", band_style)
	layout.add_child(band)
	grid = GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 16)
	grid.add_theme_constant_override("v_separation", 14)
	band.add_child(grid)
	for letter in QuestionManager.LETTERS:
		grid.add_child(_make_choice(letter))

	pause_menu = PauseMenu.new()
	add_child(pause_menu)
	pause_menu.resume_pressed.connect(_resume)
	pause_menu.skip_pressed.connect(_on_skip)
	pause_menu.end_confirmed.connect(_on_end)
	pause_menu.save_pressed.connect(_on_save_and_quit)

func _make_choice(letter: String) -> PanelContainer:
	var color: Color = UI.ANSWER_COLORS[letter]
	var panel := PanelContainer.new()
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.custom_minimum_size = Vector2(0, 86)
	var style := UI.box(color, 30, color.darkened(0.28), 0, 10)
	style.border_width_bottom = 8
	style.content_margin_left = 16
	style.content_margin_right = 16
	panel.add_theme_stylebox_override("panel", style)
	panel.resized.connect(func(): panel.pivot_offset = panel.size / 2.0)

	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", 12)
	panel.add_child(line)

	var badge := PanelContainer.new()
	badge.custom_minimum_size = Vector2(44, 44)
	badge.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	badge.add_theme_stylebox_override("panel", UI.box(Color.WHITE, 22, Color(0, 0, 0, 0.0), 0, 0))
	var badge_letter := UI.label(letter, 28, color.darkened(0.2), true)
	badge_letter.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	badge_letter.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	badge.add_child(badge_letter)
	line.add_child(badge)

	var text := UI.label("", 30, UI.ANSWER_TEXT[letter], true)
	text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	line.add_child(text)

	var check := TextureRect.new()
	check.texture = load("res://assets/icons/check_mark_button.png")
	check.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	check.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	check.custom_minimum_size = Vector2(46, 46)
	check.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	check.visible = false
	line.add_child(check)

	choice_panels[letter] = panel
	choice_texts[letter] = text
	choice_checks[letter] = check
	return panel

func _align_meadow() -> void:
	if size.y <= 0.0 or stage == null:
		return
	var stage_bottom := stage.global_position.y + stage.size.y
	var target := clampf((stage_bottom - 150.0) / size.y, 0.3, 0.9)
	if absf(target - meadow.horizon) > 0.001:
		meadow.horizon = target
	# the camera pictures fill the play area behind the animals
	for animal in animals.values():
		animal.set_feed_area(stage.global_position.y)

# ------------------------------------------------------------------ rounds
func _on_round_started(group_number: int, question_number: int) -> void:
	var q := QuestionManager.get_question(SessionManager.current_question)
	question_label.text = str(q["question"])
	question_label.add_theme_font_size_override("font_size", 38 if question_label.text.length() <= 70 else 30)

	current_letters = QuestionManager.letters_for(q)
	var longest := 0
	for letter in current_letters:
		longest = maxi(longest, str(q["choices"][letter]).length())
	var columns := current_letters.size()
	if columns > 2 and longest > 16:
		columns = 2   # long answers get two rows instead of four narrow pills
	grid.columns = columns

	for letter in QuestionManager.LETTERS:
		var has_letter: bool = current_letters.has(letter)
		choice_panels[letter].visible = has_letter
		if has_letter:
			choice_texts[letter].text = str(q["choices"][letter])
		choice_panels[letter].modulate = DIMMED       # dimmed until answering opens
		choice_panels[letter].scale = Vector2.ONE
		choice_checks[letter].visible = false

	var student_index := 0
	for zone_id in CameraManager.ZONE_IDS:
		var student_id := CameraManager.get_student_from_zone(zone_id)
		var animal: Control = animals[zone_id]
		if student_id == -1:
			animal.visible = false
			continue
		animal.visible = true
		var animal_index := _roster_index(student_id)
		animal.setup(str(StudentManager.get_student(student_id).get("name", "?")), animal_index,
			int(ScoreManager.scores.get(student_id, {}).get("score", 0)))
		student_index += 1

	timer_ring.set_time(SessionManager.answer_seconds, SessionManager.answer_seconds, false)

	var lines: Array = []
	if SessionManager.current_question == 0 and SessionManager.current_group == 0:
		lines.append("vo_welcome")
	elif group_number == 1:
		lines.append("vo_next_question")
	lines.append("vo_get_ready")
	VoiceOver.play_sequence(lines)

	phase = Phase.READY
	phase_left = SessionManager.ready_seconds
	_phase_elapsed = 0.0
	_low_played = false
	_align_meadow.call_deferred()

func _roster_index(student_id: int) -> int:
	for i in StudentManager.students.size():
		if StudentManager.students[i]["id"] == student_id:
			return i
	return 0

func _begin_answering() -> void:
	SessionManager.open_round()
	phase = Phase.ANSWERING
	phase_left = SessionManager.answer_seconds
	_phase_elapsed = 0.0
	for letter in current_letters:
		choice_panels[letter].modulate = Color.WHITE
	VoiceOver.play("vo_answer_now")

func _on_student_answered(student_id: int, _answer: String, _correct: bool) -> void:
	var zone_id := CameraManager.get_zone_for_student(student_id)
	if animals.has(zone_id):
		animals[zone_id].show_answered()

## Called by the timer running out OR by every student answering. Safe to call twice.
func finish_answering(timed_out: bool = false) -> void:
	if phase != Phase.ANSWERING:
		return
	SessionManager.close_round()
	var results := AnswerManager.finalize_round()

	var question := QuestionManager.get_question(SessionManager.current_question)
	var correct_letter := str(question["correct_answer"])
	for letter in QuestionManager.LETTERS:
		var panel: Control = choice_panels[letter]
		if letter == correct_letter:
			panel.modulate = Color.WHITE
			choice_checks[letter].visible = true
			var pop := create_tween()
			pop.tween_property(panel, "scale", Vector2(1.05, 1.05), 0.2).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		else:
			panel.modulate = Color(1, 1, 1, 0.3)

	var everyone_correct := true
	var anyone_correct := false
	var anyone_missing := false
	for zone_id in CameraManager.ZONE_IDS:
		var student_id := CameraManager.get_student_from_zone(zone_id)
		if student_id == -1 or not results.has(student_id):
			continue
		var result: Dictionary = results[student_id]
		animals[zone_id].show_result(result, ScoreManager.POINTS_PER_CORRECT,
			int(ScoreManager.scores[student_id]["score"]))
		everyone_correct = everyone_correct and bool(result["correct"])
		anyone_correct = anyone_correct or bool(result["correct"])
		anyone_missing = anyone_missing or bool(result["no_response"])

	var lines: Array = []
	if timed_out and anyone_missing:
		lines.append("vo_time_up")
	lines.append("vo_answer_" + correct_letter.to_lower())
	if everyone_correct:
		lines.append("vo_all_correct")
	elif not anyone_correct:
		lines.append("vo_try_again")
	lines.append("vo_lower_cards")
	VoiceOver.play_sequence(lines)

	phase = Phase.REVEAL
	phase_left = SessionManager.reveal_seconds
	_phase_elapsed = 0.0

func _process(delta: float) -> void:
	_align_meadow()   # cheap; keeps the grass line right even after the layout changes
	if phase == Phase.IDLE or SessionManager.paused:
		return
	phase_left -= delta
	_phase_elapsed += delta
	match phase:
		Phase.READY:
			if phase_left <= 0.0 and (not VoiceOver.busy() or _phase_elapsed >= VO_WAIT_CAP):
				_begin_answering()
		Phase.ANSWERING:
			timer_ring.set_time(maxf(phase_left, 0.0), SessionManager.answer_seconds, true)
			if not _low_played and phase_left > 0.0 and phase_left <= 5.0 and SessionManager.answer_seconds > 6.0:
				_low_played = true
				VoiceOver.play("vo_time_low")
			if phase_left <= 0.0:
				finish_answering(true)
		Phase.REVEAL:
			# let the voice finish ("the correct answer is...") before moving on
			if phase_left <= 0.0 and (not VoiceOver.busy() or _phase_elapsed >= VO_WAIT_CAP):
				phase = Phase.IDLE
				SessionManager.complete_round()

# ------------------------------------------------------------------ pause / controls
func _unhandled_input(event: InputEvent) -> void:
	if not (event is InputEventKey) or not event.pressed or event.echo:
		return
	var key: int = event.keycode
	if key == KEY_ESCAPE or key == KEY_SPACE:
		if not SessionManager.session_active:
			return
		if pause_menu.visible:
			_resume()
		else:
			_pause()
		get_viewport().set_input_as_handled()
	elif UI.is_dev_build():
		_developer_key(key)

func _camera_text() -> String:
	if CameraManager.connected:
		if CameraManager.bridge_simulated:
			return "Cameras: simulated"
		return "Cameras: OK" if CameraManager.all_cameras_ok() else "Cameras: problem"
	return "Cameras: off"

func _pause(reason: String = "", voice: String = "vo_paused") -> void:
	if pause_menu.visible or not SessionManager.session_active:
		return
	SessionManager.paused = true
	var info := "Question %d of %d   -   Group %d of %d" % [
		SessionManager.current_question + 1, SessionManager.total_questions,
		SessionManager.current_group + 1, SessionManager.groups.size()]
	if SessionManager.online:
		info += "\nQuiz: " + SessionManager.subject
	info += "\n" + _camera_text()
	pause_menu.open(info, reason)
	VoiceOver.play(voice)

func _resume() -> void:
	SessionManager.paused = false
	pause_menu.close()
	VoiceOver.play("vo_resumed")

func _on_skip() -> void:
	SessionManager.paused = false
	pause_menu.close()
	SessionManager.skip_question()

func _on_end() -> void:
	SessionManager.paused = false
	pause_menu.close()
	SessionManager.end_session()

func _on_save_and_quit() -> void:
	if SessionManager.save_and_quit():
		phase = Phase.IDLE
		SessionManager.paused = false
		get_tree().change_scene_to_file("res://scenes/MainMenu.tscn")
	elif SessionManager.session_active:
		pause_menu.reason_label.text = "Could not save the game."
		pause_menu.reason_label.visible = true
		
## If the real camera program stops mid-session, pause instead of marking students wrong.
func _on_camera_connection_changed(is_connected: bool) -> void:
	if is_connected:
		_cameras_were_live = not CameraManager.bridge_simulated
		return
	if _cameras_were_live and SessionManager.session_active:
		CameraManager.stop_bridge()
		var problem := CameraManager.launch_bridge(false)   # try to bring the cameras back by itself
		var note := "The cameras are restarting. Wait a few seconds, then press Resume." if problem == "" else problem
		_pause("The camera connection was lost.\n" + note, "vo_camera_lost")

func _on_session_completed(_finished_normally: bool) -> void:
	phase = Phase.IDLE
	SessionManager.paused = false
	VoiceOver.play("vo_session_end")
	get_tree().change_scene_to_file.call_deferred("res://scenes/Leaderboard.tscn")

## Developer only (never in an exported game): answer without cameras.
## A/B/C/D answers for the next student who has not answered; R answers for everyone.
func _developer_key(key: int) -> void:
	if not SessionManager.accepting_answers:
		return
	if key == KEY_R:
		for zone_id in CameraManager.ZONE_IDS:
			var student_id := CameraManager.get_student_from_zone(zone_id)
			if student_id != -1 and not AnswerManager.has_answered(student_id):
				CameraManager.inject_answer(zone_id, current_letters.pick_random())
		return
	var letter := ""
	match key:
		KEY_A: letter = "A"
		KEY_B: letter = "B"
		KEY_C: letter = "C"
		KEY_D: letter = "D"
	if letter == "" or not current_letters.has(letter):
		return
	for zone_id in CameraManager.ZONE_IDS:
		var student_id := CameraManager.get_student_from_zone(zone_id)
		if student_id != -1 and not AnswerManager.has_answered(student_id):
			CameraManager.inject_answer(zone_id, letter)
			return
