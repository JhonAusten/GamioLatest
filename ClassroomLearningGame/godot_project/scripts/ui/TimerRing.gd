extends Control
## Round countdown: a ring that empties, with the seconds in the middle.

const UI = preload("res://scripts/ui/UI.gd")

var total := 15.0
var left := 15.0
var active := false     # false while "get ready": shown grey and full

func _init() -> void:
	custom_minimum_size = Vector2(112, 112)

func set_time(seconds_left: float, seconds_total: float, is_active: bool) -> void:
	left = seconds_left
	total = maxf(seconds_total, 0.1)
	active = is_active
	queue_redraw()

func _draw() -> void:
	var center := size / 2.0
	var radius := minf(size.x, size.y) / 2.0 - 4.0
	draw_circle(center, radius, Color(1, 1, 1, 0.96))
	draw_arc(center, radius - 10.0, 0.0, TAU, 64, Color("#E5E7EB"), 11.0, true)
	var fraction := clampf(left / total, 0.0, 1.0)
	var color := UI.GREEN
	if not active:
		color = Color("#9CA3AF")
	elif left <= 5.0:
		color = UI.RED
	elif left <= 8.0:
		color = Color("#F59E0B")
	if fraction > 0.0:
		draw_arc(center, radius - 10.0, -PI / 2.0, -PI / 2.0 + TAU * fraction, 64, color, 11.0, true)
	var font := UI.bold_font()
	var text := str(int(ceil(left)))
	var font_size := 46
	var metrics := font.get_string_size(text, HORIZONTAL_ALIGNMENT_CENTER, -1, font_size)
	var baseline := center.y + (font.get_ascent(font_size) - font.get_descent(font_size)) / 2.0
	draw_string(font, Vector2(center.x - metrics.x / 2.0, baseline), text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size, UI.INK if active else UI.MUTED)
