extends SceneTree
## Renders screenshots of the main screens:
##   xvfb-run -a godot --path . --rendering-driver opengl3 --resolution 1280x720 -s res://tests/screenshots.gd
## PNGs go to the folder given by env SHOT_DIR (default /tmp/shots).

var out_dir = "/tmp/shots"

func shot(name: String) -> void:
	await create_timer(0.9).timeout
	var img = root.get_texture().get_image()
	img.save_png("%s/%s.png" % [out_dir, name])
	print("saved ", name)

func _initialize() -> void:
	if OS.get_environment("SHOT_DIR") != "":
		out_dir = OS.get_environment("SHOT_DIR")
	DirAccess.make_dir_recursive_absolute(out_dir)
	await process_frame
	await process_frame
	var SM = root.get_node("SessionManager")
	var QM = root.get_node("QuestionManager")
	var STU = root.get_node("StudentManager")
	var CAM = root.get_node("CameraManager")
	var ANS = root.get_node("AnswerManager")
	var UI = load("res://scripts/ui/UI.gd")

	# ---- main menus
	UI.preview_exported = true
	var menu = load("res://scenes/MainMenu.tscn").instantiate()
	root.add_child(menu)
	await shot("01_main_menu_exported")
	menu.queue_free()
	UI.preview_exported = false
	menu = load("res://scenes/MainMenu.tscn").instantiate()
	root.add_child(menu)
	await shot("02_main_menu_editor")
	menu.queue_free()
	await process_frame

	# ---- quiz screen with the reference question
	STU.load_from_server([{"id": 1, "name": "Hamdell Crane"}, {"id": 2, "name": "Mary Jane"}, {"id": 3, "name": "John Cabornay"}, {"id": 4, "name": "Rose Rama"},
		{"id": 5, "name": "Jade F."}, {"id": 6, "name": "Mariane V."}])
	QM.set_from_server([
		{"text": "Which animal is the tallest?", "options": ["Camel", "Giraffe", "Elephant", "Horse"], "correct": 1},
		{"text": "What do plants need from the sun to make their own food and grow big and strong?", "options": ["Sunlight energy", "Candy and sugar", "Plastic bags", "Sand from the beach"], "correct": 0},
		{"text": "True or false: a spider has eight legs.", "options": ["True", "False"], "correct": 0},
	])
	SM.online = true
	SM.subject = "Animals"
	SM.ready_seconds = 600.0
	SM.answer_seconds = 15.0
	SM.reveal_seconds = 600.0
	var game = load("res://scenes/QuizGame.tscn").instantiate()
	root.add_child(game)
	await process_frame
	await shot("10_quiz_get_ready")

	game._begin_answering()
	await shot("11_quiz_answering_start")
	game.phase_left = 4.0
	CAM.inject_answer("C1_L", "B")
	CAM.inject_answer("C2_L", "A")
	await shot("12_quiz_answering_two_locked_low_time")

	CAM.inject_answer("C1_R", "B")
	CAM.inject_answer("C2_R", "C")   # 4 answered -> reveal starts
	await shot("13_quiz_reveal_mixed")

	game._unhandled_input(_key(KEY_SPACE))
	await shot("14_quiz_pause_window")
	game.pause_menu._ask_to_confirm()
	await shot("15_quiz_end_confirm")
	game._on_skip()

	# question 2: long answers -> two rows, 2 students only (second group of 2 is group 2; skip to see)
	await shot("16_quiz_long_answers_ready")
	game._begin_answering()
	game.phase_left = 12.0
	CAM.inject_answer("C1_L", "A")
	await shot("17_quiz_long_answers_answering")

	SM.skip_question()
	game._begin_answering()
	await shot("18_quiz_true_false")

	# ---- leaderboard
	SM.end_session()
	await create_timer(0.5).timeout
	await shot("20_leaderboard")
	print("DONE")
	quit()

func _key(code: int) -> InputEventKey:
	var event = InputEventKey.new()
	event.keycode = code
	event.pressed = true
	return event
