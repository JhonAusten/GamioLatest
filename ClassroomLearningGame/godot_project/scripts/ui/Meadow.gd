extends Control
## Cartoon meadow, drawn by code: lime sky, sun, rolling hills, trees with apples,
## grass and flowers. No image files, so it scales to any screen size.

var horizon := 0.6:
	set(value):
		horizon = value
		queue_redraw()

func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE

func _ready() -> void:
	resized.connect(queue_redraw)

func _draw() -> void:
	var w := size.x
	var h := size.y
	var hy := h * horizon
	var s := h / 720.0

	# sky
	var top := Color("#B2E517")
	var low := Color("#A2DE25")
	draw_polygon(PackedVector2Array([Vector2(0, 0), Vector2(w, 0), Vector2(w, hy + 2), Vector2(0, hy + 2)]),
		PackedColorArray([top, top, low, low]))

	# sun
	var sun := Vector2(w * 0.09, 78 * s)
	draw_circle(sun, 62 * s, Color(1, 0.96, 0.55, 0.30))
	draw_circle(sun, 44 * s, Color("#FFE45C"))

	# clouds
	for cloud in [Vector2(w * 0.33, h * 0.27), Vector2(w * 0.70, h * 0.23)]:
		for part in [Vector2(0, 0), Vector2(34, 6), Vector2(-34, 8), Vector2(66, 14), Vector2(-64, 14)]:
			draw_circle(cloud + part * s, (26 if part.x == 0 else 20) * s, Color(1, 1, 1, 0.55))

	# far hills
	draw_circle(Vector2(w * 0.20, hy + 150 * s), 230 * s, Color("#8FD32B"))
	draw_circle(Vector2(w * 0.62, hy + 190 * s), 280 * s, Color("#97D82C"))
	draw_circle(Vector2(w * 0.95, hy + 140 * s), 210 * s, Color("#8FD32B"))

	# trees (behind the front grass)
	_tree(w * 0.055, hy + 40 * s, 1.15 * s)
	_tree(w * 0.175, hy + 24 * s, 0.70 * s)
	_tree(w * 0.825, hy + 24 * s, 0.70 * s)
	_tree(w * 0.945, hy + 40 * s, 1.15 * s)

	# ground
	var g_top := Color("#B7E65A")
	var g_bottom := Color("#9AD93B")
	draw_polygon(PackedVector2Array([Vector2(0, hy), Vector2(w, hy), Vector2(w, h), Vector2(0, h)]),
		PackedColorArray([g_top, g_top, g_bottom, g_bottom]))

	# grass blades along the horizon
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var greens := [Color("#3FA82E"), Color("#58BE2C"), Color("#33A030")]
	var x := -8.0
	while x < w + 10.0:
		var blade := rng.randf_range(12.0, 26.0) * s
		draw_colored_polygon(PackedVector2Array([Vector2(x, hy + 6 * s), Vector2(x + 6 * s, hy - blade), Vector2(x + 13 * s, hy + 6 * s)]),
			greens[rng.randi() % greens.size()])
		x += 9.0 * s

	# flowers on the grass
	for i in 9:
		var fx := rng.randf_range(0.25, 0.75) * w
		var fy := hy + rng.randf_range(24.0, 70.0) * s
		draw_circle(Vector2(fx, fy), 6 * s, Color("#FF7BAC"))
		draw_circle(Vector2(fx, fy), 2.5 * s, Color("#FFE45C"))

func _tree(x: float, base_y: float, k: float) -> void:
	draw_rect(Rect2(x - 17 * k, base_y - 135 * k, 34 * k, 135 * k), Color("#7B4A24"))
	draw_circle(Vector2(x, base_y - 190 * k), 92 * k, Color("#38B84F"))
	draw_circle(Vector2(x - 58 * k, base_y - 140 * k), 62 * k, Color("#2EA848"))
	draw_circle(Vector2(x + 58 * k, base_y - 146 * k), 64 * k, Color("#32B04B"))
	for apple in [Vector2(-30, -200), Vector2(40, -170), Vector2(-62, -135), Vector2(70, -150), Vector2(10, -235)]:
		draw_circle(Vector2(x, base_y) + apple * k, 9 * k, Color("#E0393E"))
