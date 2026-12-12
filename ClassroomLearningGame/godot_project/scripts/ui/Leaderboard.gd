extends Control

const UI = preload("res://scripts/ui/UI.gd")

const COLUMNS := [
	{"title": "Rank", "width": 60},
	{"title": "Student", "width": 0},      # 0 = expands
	{"title": "Score", "width": 80},
	{"title": "Correct", "width": 90},
	{"title": "Incorrect", "width": 100},
	{"title": "No response", "width": 120},
	{"title": "Accuracy", "width": 100},
	{"title": "Answered", "width": 100},
]

func _ready() -> void:
	UI.background(self, 0.72)
	var margin := UI.margin(self, 28)
	var root := VBoxContainer.new()
	root.add_theme_constant_override("separation", 12)
	margin.add_child(root)

	var top := HBoxContainer.new()
	root.add_child(top)
	top.add_child(UI.title("Leaderboard", 50))
	top.add_child(UI.spacer())
	if SessionManager.last_saved_path != "":
		var folder := UI.button("Open results folder")
		folder.pressed.connect(func(): OS.shell_open(ProjectSettings.globalize_path(SessionManager.RESULTS_DIR)))
		top.add_child(folder)
	var menu := UI.button("Main menu", true)
	menu.pressed.connect(func(): get_tree().change_scene_to_file("res://scenes/MainMenu.tscn"))
	top.add_child(menu)

	if SessionManager.last_session_online:
		sync_label = UI.label("", 16, UI.MUTED, true)
		sync_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		var sync_panel := UI.panel(Color(1, 1, 1, 0.95), 10)
		sync_panel.add_child(sync_label)
		root.add_child(sync_panel)
		_update_sync()

	var ranked := LeaderboardManager.get_ranked_students()
	if ranked.is_empty():
		var empty := UI.panel()
		empty.add_child(UI.label("No results yet - run a session first.", 20, UI.MUTED))
		root.add_child(empty)
		return

	root.add_child(_build_podium(ranked))

	root.add_child(_row_panel(_titles(), true))
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	root.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 4)
	scroll.add_child(list)
	for entry in ranked:
		list.add_child(_row_panel([
			str(entry["rank"]),
			str(entry["name"]),
			str(entry["score"]),
			str(entry["correct"]),
			str(entry["incorrect"]),
			str(entry["no_response"]),
			"%d%%" % entry["accuracy"],
			"%d/%d" % [entry["answered"], SessionManager.total_questions],
		], false))

var sync_label: Label

func _process(_delta: float) -> void:
	if sync_label != null:
		_update_sync()

func _update_sync() -> void:
	if GameApi.pending > 0:
		sync_label.text = "Sending results to the dashboard..."
		sync_label.add_theme_color_override("font_color", UI.MUTED)
	elif GameApi.failures > 0:
		sync_label.text = "%d result(s) could not be sent to the dashboard (%s). Everything is saved on this computer: %s" % [
			GameApi.failures, GameApi.last_error, ProjectSettings.globalize_path(SessionManager.last_saved_path)]
		sync_label.add_theme_color_override("font_color", UI.RED)
	else:
		sync_label.text = "Results sent to the dashboard."
		sync_label.add_theme_color_override("font_color", UI.GREEN)

func _titles() -> Array:
	var titles: Array = []
	for column in COLUMNS:
		titles.append(column["title"])
	return titles

func _row_panel(values: Array, header: bool) -> PanelContainer:
	var panel := UI.panel(UI.GREEN_SOFT if header else UI.CARD, 8)
	var line := HBoxContainer.new()
	panel.add_child(line)
	for i in COLUMNS.size():
		var cell := UI.label(str(values[i]), 16 if not header else 14, UI.GREEN if header else UI.TEXT)
		cell.clip_text = true
		if COLUMNS[i]["width"] == 0:
			cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		else:
			cell.custom_minimum_size = Vector2(COLUMNS[i]["width"], 0)
		line.add_child(cell)
	return panel

func _build_podium(ranked: Array) -> Control:
	var podium := HBoxContainer.new()
	podium.alignment = BoxContainer.ALIGNMENT_CENTER
	podium.add_theme_constant_override("separation", 16)
	podium.custom_minimum_size = Vector2(0, 230)

	# Display order: 2nd, 1st, 3rd. Only students that exist are shown.
	var order := [1, 0, 2]
	var heights := {0: 130, 1: 95, 2: 70}
	var colors := {0: Color("#E0B43A"), 1: Color("#9CA3AF"), 2: Color("#B9835A")}
	for position in order:
		if position >= ranked.size():
			continue
		var entry: Dictionary = ranked[position]
		var column := VBoxContainer.new()
		column.size_flags_vertical = Control.SIZE_SHRINK_END
		column.custom_minimum_size = Vector2(190, 0)
		var name_label := UI.title(str(entry["name"]), 26, 9)
		name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		name_label.clip_text = true
		var score_label := UI.title("%d pts" % entry["score"], 20, 7)
		score_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		var block := PanelContainer.new()
		block.custom_minimum_size = Vector2(0, heights[position])
		block.add_theme_stylebox_override("panel", UI.box(colors[position], 10, colors[position].darkened(0.2), 2, 8))
		var rank_label := UI.label(str(entry["rank"]), 46, Color.WHITE, true)
		rank_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		rank_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		block.add_child(rank_label)
		column.add_child(name_label)
		column.add_child(score_label)
		column.add_child(block)
		podium.add_child(column)
	return podium
