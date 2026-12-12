extends RefCounted
## Shared look for every screen. Use via:   const UI = preload("res://scripts/ui/UI.gd")

const Meadow = preload("res://scripts/ui/Meadow.gd")

const GREEN := Color("#135E4B")
const GREEN_DARK := Color("#0E4839")
const GREEN_SOFT := Color("#DCEFE8")
const INK := Color("#1E3A0F")        # dark green-black, readable on the meadow
const TEXT := Color("#1F2937")
const MUTED := Color("#6B7280")
const BORDER := Color("#D6DCE2")
const CARD := Color("#FFFFFF")
const RED := Color("#D6473B")
const AMBER := Color("#B7791F")

# Same hues as the printed answer cards (red, blue, green, yellow), made candy-bright.
const ANSWER_COLORS := {
	"A": Color("#E5484D"),
	"B": Color("#2F9BEA"),
	"C": Color("#35B35F"),
	"D": Color("#FFC531"),
}
const ANSWER_TEXT := {
	"A": Color.WHITE,
	"B": Color.WHITE,
	"C": Color.WHITE,
	"D": Color("#4A3500"),
}

## Screenshot tests set this to preview the exported game (no developer tools).
static var preview_exported := false
static var _bold_font: FontVariation

## True when running from the Godot editor. Developer-only things (offline practice,
## keyboard answer shortcuts) appear only then, never in an exported game.
static func is_dev_build() -> bool:
	return OS.has_feature("editor") and not preview_exported

static func bold_font() -> Font:
	if _bold_font == null:
		var font := FontVariation.new()
		font.base_font = load("res://assets/fonts/Baloo2.ttf")
		font.variation_opentype = {2003265652: 700}   # 2003265652 = the "wght" (weight) axis
		_bold_font = font
	return _bold_font

static func box(bg: Color, radius: int = 12, border: Color = BORDER, border_width: int = 1, pad: int = 12) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = bg
	sb.set_corner_radius_all(radius)
	sb.border_color = border
	sb.set_border_width_all(border_width)
	sb.set_content_margin_all(pad)
	return sb

## Cartoon meadow behind a screen. horizon = where the grass starts (0..1 of the height).
static func background(parent: Control, horizon: float = 0.6) -> Control:
	var meadow := Meadow.new()
	meadow.horizon = horizon
	parent.add_child(meadow)
	meadow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	return meadow

static func margin(parent: Control, amount: int = 24) -> MarginContainer:
	var m := MarginContainer.new()
	parent.add_child(m)
	m.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for side in ["left", "right", "top", "bottom"]:
		m.add_theme_constant_override("margin_" + side, amount)
	return m

static func label(text: String, size: int = 16, color: Color = TEXT, bold: bool = false) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", color)
	if bold:
		l.add_theme_font_override("font", bold_font())
	return l

## Big heading with a white sticker outline, readable on the meadow.
static func title(text: String, size: int = 44, outline: int = 14) -> Label:
	var l := label(text, size, INK, true)
	l.add_theme_color_override("font_outline_color", Color.WHITE)
	l.add_theme_constant_override("outline_size", outline)
	return l

static func spacer() -> Control:
	var c := Control.new()
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return c

static func panel(bg: Color = CARD, pad: int = 16) -> PanelContainer:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", box(bg, 22, Color(0, 0, 0, 0.08), 2, pad))
	return p

static func button(text: String, primary: bool = false, min_size: Vector2 = Vector2(150, 44)) -> Button:
	var b := Button.new()
	b.text = text
	b.custom_minimum_size = min_size
	b.add_theme_font_size_override("font_size", 18)
	b.add_theme_font_override("font", bold_font())
	var normal := box(GREEN if primary else CARD, 14, GREEN_DARK if primary else BORDER, 2, 10)
	normal.border_width_bottom = 5
	var hover := box(GREEN_DARK if primary else GREEN_SOFT, 14, GREEN_DARK, 2, 10)
	hover.border_width_bottom = 5
	var pressed := box(GREEN_DARK if primary else GREEN_SOFT, 14, GREEN_DARK, 2, 10)
	pressed.border_width_bottom = 2
	var off := box(Color("#E5E7EB"), 14, BORDER, 2, 10)
	b.add_theme_stylebox_override("normal", normal)
	b.add_theme_stylebox_override("hover", hover)
	b.add_theme_stylebox_override("pressed", pressed)
	b.add_theme_stylebox_override("disabled", off)
	b.add_theme_stylebox_override("focus", box(Color(0, 0, 0, 0), 14, Color("#FFC531"), 3, 10))
	var font_color := Color.WHITE if primary else TEXT
	b.add_theme_color_override("font_color", font_color)
	b.add_theme_color_override("font_hover_color", font_color)
	b.add_theme_color_override("font_pressed_color", font_color)
	b.add_theme_color_override("font_focus_color", font_color)
	b.add_theme_color_override("font_disabled_color", MUTED)
	return b

static func line_edit(placeholder: String = "") -> LineEdit:
	var e := LineEdit.new()
	e.placeholder_text = placeholder
	e.custom_minimum_size = Vector2(0, 44)
	e.add_theme_font_size_override("font_size", 18)
	e.add_theme_color_override("font_color", TEXT)
	e.add_theme_color_override("font_placeholder_color", Color("#9CA3AF"))
	e.add_theme_color_override("caret_color", GREEN)
	e.add_theme_stylebox_override("normal", box(Color("#F9FAFB"), 12, BORDER, 2, 10))
	e.add_theme_stylebox_override("focus", box(Color.WHITE, 12, GREEN, 2, 10))
	return e
