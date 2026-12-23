extends RefCounted
## Colours, theme, small building blocks and number formats shared by every screen.

const BACK := Color("07131f")
const PANEL := Color("0b1d2ef2")
const LINE := Color("2b5a75")
const TEAL := Color("3fe0d0")
const GOLD := Color("ecd09a")
const TEXT := Color("e4eef5")
const MUTED := Color("9db4c4")
const GOOD := Color("6fdc9a")
const WARN := Color("ffc861")
const BAD := Color("ff8a78")


static func box(fill: Color, line: Color, width := 1, radius := 5, pad := 12) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = fill
	s.border_color = line
	s.set_border_width_all(width)
	s.set_corner_radius_all(radius)
	s.set_content_margin_all(pad)
	return s


static func make_theme() -> Theme:
	var t := Theme.new()
	var plain := SystemFont.new()
	plain.font_names = PackedStringArray(["Segoe UI", "Noto Sans", "sans-serif"])
	var strong := SystemFont.new()
	strong.font_names = plain.font_names
	strong.font_weight = 600
	var serif := SystemFont.new()
	serif.font_names = PackedStringArray(["Georgia", "Noto Serif", "serif"])
	t.default_font = plain
	t.default_font_size = 17
	t.set_color("font_color", "Label", TEXT)
	for v in [["Title", serif, 40, GOLD], ["Heading", serif, 25, GOLD], ["Section", strong, 15, GOLD],
			["Strong", strong, 17, TEXT], ["Big", strong, 23, TEXT], ["Muted", plain, 15, MUTED], ["Error", plain, 16, BAD], ["Warn", plain, 16, WARN]]:
		t.set_type_variation(v[0], "Label")
		t.set_font("font", v[0], v[1])
		t.set_font_size("font_size", v[0], v[2])
		t.set_color("font_color", v[0], v[3])
	var focus := box(Color.TRANSPARENT, GOLD, 2)
	for kind in ["Button", "Primary", "Quiet", "Chosen"]:
		if kind != "Button":
			t.set_type_variation(kind, "Button")
		var fill := Color("10293d")
		var line := LINE
		if kind == "Primary":
			fill = Color("0d6d78")
			line = TEAL
		elif kind == "Quiet":
			fill = Color.TRANSPARENT
			line = Color.TRANSPARENT
		elif kind == "Chosen":
			fill = Color("12475a")
			line = TEAL
		t.set_stylebox("normal", kind, box(fill, line, 1, 5, 10))
		t.set_stylebox("hover", kind, box(fill.lightened(0.12) if fill.a > 0 else Color("16344a"), TEAL, 1, 5, 10))
		t.set_stylebox("pressed", kind, box(fill.darkened(0.2), TEAL, 1, 5, 10))
		t.set_stylebox("disabled", kind, box(Color("0d1c29"), Color("24394a"), 1, 5, 10))
		t.set_stylebox("focus", kind, focus)
		t.set_color("font_color", kind, TEXT)
		t.set_color("font_disabled_color", kind, Color("7a8f9e"))
		if kind == "Primary":
			t.set_font("font", kind, strong)
	t.set_stylebox("panel", "PanelContainer", box(PANEL, LINE, 1, 6, 18))
	t.set_type_variation("Card", "PanelContainer")
	t.set_stylebox("panel", "Card", box(Color("10293db0"), Color("1f4358"), 1, 5, 11))
	t.set_type_variation("Strip", "PanelContainer")
	var strip := box(Color("081826f5"), LINE, 0, 0, 9)
	strip.content_margin_left = 20
	strip.content_margin_right = 20
	t.set_stylebox("panel", "Strip", strip)
	t.set_stylebox("normal", "LineEdit", box(Color("081826"), LINE, 1, 5, 10))
	t.set_stylebox("focus", "LineEdit", box(Color("0b2234"), GOLD, 2, 5, 10))
	t.set_color("font_color", "LineEdit", TEXT)
	t.set_color("font_placeholder_color", "LineEdit", Color("7a93a4"))
	for state in ["normal", "hover", "pressed", "hover_pressed", "disabled"]:
		t.set_stylebox(state, "CheckBox", box(Color.TRANSPARENT, Color.TRANSPARENT, 0, 5, 6))
	t.set_stylebox("focus", "CheckBox", focus)
	t.set_icon("unchecked", "CheckBox", _tick_box(false))
	t.set_icon("checked", "CheckBox", _tick_box(true))
	t.set_color("font_color", "CheckBox", TEXT)
	var rule := StyleBoxLine.new()
	rule.color = Color("24485e")
	t.set_stylebox("separator", "HSeparator", rule)
	t.set_constant("separation", "HSeparator", 8)
	t.set_stylebox("panel", "TooltipPanel", box(Color("06101a"), LINE, 1, 4, 8))
	return t


static func _tick_box(on: bool) -> ImageTexture:
	var picture := Image.create(20, 20, false, Image.FORMAT_RGBA8)
	picture.fill(TEAL if on else MUTED)
	picture.fill_rect(Rect2i(2, 2, 16, 16), Color("0a1722"))
	if on:
		for n in 11:
			var y := 9 + n if n < 4 else 15 - n
			picture.fill_rect(Rect2i(4 + n, y - 1, 2, 4), TEAL)
	return ImageTexture.create_from_image(picture)


static func label(text: String, kind := "", wrap := false) -> Label:
	var l := Label.new()
	l.text = text
	l.theme_type_variation = kind
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


static func button(text: String, action: Callable, kind := "Button") -> Button:
	var b := Button.new()
	b.text = text
	b.theme_type_variation = kind
	b.pressed.connect(action)
	b.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	return b


static func column(children: Array, gap := 10) -> VBoxContainer:
	var c := VBoxContainer.new()
	c.add_theme_constant_override("separation", gap)
	for child in children:
		c.add_child(child)
	return c


static func row(children: Array, gap := 10) -> HBoxContainer:
	var c := HBoxContainer.new()
	c.add_theme_constant_override("separation", gap)
	for child in children:
		c.add_child(child)
	return c


static func panel(child: Control, kind := "PanelContainer") -> PanelContainer:
	var p := PanelContainer.new()
	p.theme_type_variation = "" if kind == "PanelContainer" else kind
	p.add_child(child)
	return p


static func grow(c: Control) -> Control:
	c.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return c


static func pair(name: String, value: String, tip := "", color := TEXT) -> HBoxContainer:
	var v := label(value, "Strong")
	v.add_theme_color_override("font_color", color)
	var r := row([grow(label(name, "Muted")), v])
	r.tooltip_text = tip
	return r


static func scroll(child: Control) -> ScrollContainer:
	var s := ScrollContainer.new()
	s.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	s.follow_focus = true
	var m := MarginContainer.new()
	m.add_theme_constant_override("margin_right", 14)
	m.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	m.add_child(child)
	s.add_child(m)
	return s


static func clear(c: Node) -> void:
	for child in c.get_children():
		c.remove_child(child)
		child.queue_free()


static func number(value: float, decimals := 0) -> String:
	var text := String.num(absf(value), decimals)
	if decimals and not text.contains("."):
		text += ".0"
	var parts := text.split(".")
	var whole := parts[0]
	var out := ""
	while whole.length() > 3:
		out = "," + whole.right(3) + out
		whole = whole.left(whole.length() - 3)
	out = whole + out + ("." + parts[1] if parts.size() > 1 else "")
	return ("-" if value < 0 and out.trim_prefix("0").trim_prefix(".").trim_prefix("0") != "" else "") + out


static func money(minor: float) -> String:
	return number(minor / 100.0) + " C"


static func short_money(minor: float) -> String:
	var c := minor / 100.0
	if absf(c) >= 1e6:
		return number(c / 1e6, 1) + "M C"
	return money(minor) if absf(c) < 1e4 else number(c / 1e3, 1) + "K C"


static func words(id: String) -> String:
	return id.replace("_", " ").capitalize() if id.length() < 4 else id.replace("_", " ").left(1).to_upper() + id.replace("_", " ").substr(1)
