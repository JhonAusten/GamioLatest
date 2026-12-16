extends Control
## One student, shown as an animal standing on the grass with a name tag and a score bubble.
## States: waiting (gentle bob) -> answered (locked in) -> result (correct / wrong / no response).

const UI = preload("res://scripts/ui/UI.gd")

const ANIMALS := ["elephant", "giraffe", "monkey_face", "rabbit_face", "lion", "panda",
	"tiger_face", "frog", "koala", "penguin", "fox", "pig_face"]
const MIN_SIZE := Vector2(230, 336)
const HIDDEN_ALPHA := 0.22       # how see-through the animals are until the answer is revealed
const FEED_MIN_HEIGHT := 120.0   # below this there is no room for the camera picture, so it is hidden
const ICONS := {
	"answered": "check_mark_button",
	"correct": "sparkles",
	"wrong": "cross_mark",
	"none": "zzz",
}

var holder: Control
var animal: TextureRect
var badge: TextureRect
var pill: PanelContainer
var name_label: Label
var score_label: Label
var zone_id := ""                 # which camera zone this student stands in (set by QuizGame)
var feed_frame: PanelContainer
var feed_picture: TextureRect
var feed_empty: Label
var _feed_room := false           # is the camera picture tall enough to show?
var _feed_top := -1.0e9           # what set_feed_area() last used (so it only re-lays out when it changes)

var lift := 0.0:
	set(value):
		lift = value
		if animal != null:
			animal.offset_top = value
			animal.offset_bottom = value

var _bobbing := true
var _time := 0.0
var _phase := randf() * TAU
var _tween: Tween
var _fade: Tween

func _init() -> void:
	custom_minimum_size = MIN_SIZE
	size_flags_vertical = Control.SIZE_SHRINK_END
	size_flags_horizontal = Control.SIZE_EXPAND_FILL

	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 4)
	column.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(column)

	holder = Control.new()
	holder.custom_minimum_size = Vector2(0, 280)
	holder.size_flags_vertical = Control.SIZE_EXPAND_FILL
	column.add_child(holder)

	animal = TextureRect.new()
	animal.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	animal.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	animal.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(animal)
	animal.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	animal.resized.connect(func(): animal.pivot_offset = animal.size / 2.0)

	badge = TextureRect.new()
	badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	badge.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	badge.mouse_filter = Control.MOUSE_FILTER_IGNORE
	badge.visible = false
	holder.add_child(badge)
	badge.set_anchors_and_offsets_preset(Control.PRESET_TOP_RIGHT)
	badge.offset_left = -78.0
	badge.offset_right = -6.0
	badge.offset_top = 2.0
	badge.offset_bottom = 74.0
	badge.pivot_offset = Vector2(36, 36)

	pill = PanelContainer.new()
	pill.size_flags_horizontal = Control.SIZE_FILL
	column.add_child(pill)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	pill.add_child(row)
	name_label = UI.label("", 22, UI.INK, true)
	name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name_label.clip_text = true
	row.add_child(name_label)
	var bubble := PanelContainer.new()
	bubble.add_theme_stylebox_override("panel", UI.box(Color("#FFC531"), 20, Color("#E0A800"), 2, 2))
	score_label = UI.label("0", 18, Color("#4A3500"), true)
	score_label.custom_minimum_size = Vector2(26, 0)
	score_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	bubble.add_child(score_label)
	row.add_child(bubble)
	_style_pill(Color(1, 1, 1, 0.92), Color(0, 0, 0, 0.10))

	# live camera picture of this student's zone, drawn in the free space above the animal
	feed_frame = PanelContainer.new()
	feed_frame.add_theme_stylebox_override("panel", UI.box(Color(0.106, 0.165, 0.2, 0.5), 20, Color(1, 1, 1, 0.9), 4, 4))
	feed_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	feed_frame.visible = false
	add_child(feed_frame)
	move_child(feed_frame, 0)          # first child = drawn first = behind the animal and the name tag
	feed_frame.anchor_left = 0.5
	feed_frame.anchor_right = 0.5
	feed_picture = TextureRect.new()
	feed_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	feed_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	feed_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	feed_frame.add_child(feed_picture)
	feed_empty = UI.label("No camera", 16, Color("#C9D6DD"), true)
	feed_empty.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	feed_empty.size_flags_vertical = Control.SIZE_SHRINK_BEGIN   # sit at the top, where the animal does not cover it
	feed_empty.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	feed_empty.add_theme_constant_override("outline_size", 4)
	feed_empty.mouse_filter = Control.MOUSE_FILTER_IGNORE
	feed_frame.add_child(feed_empty)

func _process(delta: float) -> void:
	if _bobbing and visible:
		_time += delta
		lift = sin(_time * 2.2 + _phase) * 5.0
	feed_frame.visible = _feed_room and CameraManager.preview_enabled
	if feed_frame.visible:
		var picture := CameraManager.get_preview(zone_id)
		feed_picture.texture = picture
		feed_empty.visible = picture == null

## QuizGame tells each student where the play area starts (its top edge, in screen coordinates).
## The camera picture fills everything from there down to this animal's feet, behind the animal.
func set_feed_area(stage_top: float) -> void:
	var rect := get_global_rect()
	var top := stage_top - rect.position.y                           # top of the play area, relative to this animal
	var bottom := holder.get_global_rect().end.y - rect.position.y   # the animal's feet
	if is_equal_approx(top, _feed_top) and is_equal_approx(bottom, feed_frame.offset_bottom):
		return
	_feed_top = top
	_feed_room = bottom - top >= FEED_MIN_HEIGHT
	var half_width := (size.x - 8.0) / 2.0
	feed_frame.offset_left = -half_width
	feed_frame.offset_right = half_width
	feed_frame.offset_top = top
	feed_frame.offset_bottom = bottom

## animal_index chooses the picture (the same student always gets the same animal).
func setup(student_name: String, animal_index: int, score: int) -> void:
	name_label.text = student_name
	animal.texture = load("res://assets/animals/%s.png" % ANIMALS[animal_index % ANIMALS.size()])
	set_score(score)
	show_waiting()

func set_score(value: int) -> void:
	score_label.text = str(value)

func _style_pill(bg: Color, border: Color) -> void:
	pill.add_theme_stylebox_override("panel", UI.box(bg, 24, border, 2, 6))

func _stop_tween() -> void:
	if _tween != null and _tween.is_valid():
		_tween.kill()
	_tween = null

func _reset() -> void:
	_stop_tween()
	if _fade != null and _fade.is_valid():
		_fade.kill()
	_fade = null
	animal.rotation = 0.0
	animal.scale = Vector2.ONE
	animal.modulate = Color(1, 1, 1, HIDDEN_ALPHA)   # see-through while the students answer, so their camera picture shows
	badge.visible = false
	lift = 0.0

## The answer is revealed: the animal fades in (or stays a bit see-through when nobody answered).
func _reveal(target: Color) -> void:
	_fade = create_tween()
	_fade.tween_property(animal, "modulate", target, 0.35)

func _show_badge(kind: String) -> void:
	badge.texture = load("res://assets/icons/%s.png" % ICONS[kind])
	badge.visible = true
	badge.scale = Vector2(0.2, 0.2)
	var pop := create_tween()
	pop.tween_property(badge, "scale", Vector2.ONE, 0.25).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

func show_waiting() -> void:
	_reset()
	_bobbing = true
	_style_pill(Color(1, 1, 1, 0.92), Color(0, 0, 0, 0.10))

## The answer is locked in. Correctness stays hidden until the reveal.
func show_answered() -> void:
	_reset()
	_bobbing = false
	_show_badge("answered")
	_style_pill(Color("#E3F6D0"), Color("#58BE2C"))
	_tween = create_tween()
	_tween.tween_property(animal, "scale", Vector2(1.14, 1.14), 0.14).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	_tween.tween_property(animal, "scale", Vector2.ONE, 0.18).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)

## result = {"answer", "correct", "no_response"}
func show_result(result: Dictionary, points: int, new_score: int) -> void:
	_reset()
	_bobbing = false
	set_score(new_score)
	if result.get("no_response", false):
		_show_badge("none")
		_reveal(Color(1, 1, 1, 0.55))
		_style_pill(Color("#FFF3D6"), Color("#E0A800"))
	elif result.get("correct", false):
		_show_badge("correct")
		_reveal(Color.WHITE)
		_style_pill(Color("#CFF2B5"), Color("#35B35F"))
		_tween = create_tween()
		for i in 2:
			_tween.tween_property(self, "lift", -42.0, 0.17).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
			_tween.tween_property(self, "lift", 0.0, 0.17).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		_float_text("+%d" % points, Color("#2E8B1F"))
	else:
		_show_badge("wrong")
		_reveal(Color(0.82, 0.82, 0.88, 1))
		_style_pill(Color("#FBE0DE"), Color("#E5484D"))
		_tween = create_tween()
		for angle in [0.14, -0.14, 0.10, -0.10, 0.0]:
			_tween.tween_property(animal, "rotation", angle, 0.07)

func _float_text(text: String, color: Color) -> void:
	var l := UI.label(text, 34, color, true)
	l.add_theme_color_override("font_outline_color", Color.WHITE)
	l.add_theme_constant_override("outline_size", 10)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	holder.add_child(l)
	l.position = Vector2(holder.size.x / 2.0 - 26.0, 20.0)
	var tween := create_tween().set_parallel(true)
	tween.tween_property(l, "position:y", -30.0, 0.9)
	tween.tween_property(l, "modulate:a", 0.0, 0.9).set_delay(0.3)
	tween.chain().tween_callback(l.queue_free)