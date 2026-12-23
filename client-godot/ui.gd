extends RefCounted
## Colours, theme, small building blocks and number formats shared by every screen.

const Frame := preload("res://view/frame.gd")
const BACK := Color("07131f")
const PANEL := Color("0b1d2ef2")
const LINE := Color("3a627c")
const TEAL := Color("3fe0d0")
const GOLD := Color("ecd09a")
const TEXT := Color("e4eef5")
const MUTED := Color("9db4c4")
const CREAM := Color("f0e6d2")
const AMBER := Color("f3bd4f")
const BLUE := Color("6fa8dc")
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


## The box of panels and buttons; see view/frame.gd.
static func frame(top: Color, bottom: Color, line: Color, pad := 12.0, cut := 7.0, bracket := Color.TRANSPARENT, glow := Color.TRANSPARENT) -> StyleBox:
	var s := Frame.new()
	s.top = top
	s.bottom = bottom
	s.line = line
	s.cut = cut
	s.bracket = bracket
	s.glow = glow
	s.set_content_margin_all(pad)
	return s


static func _font(names: Array, weight := 400, stretch := 100, slanted := false) -> SystemFont:
	var f := SystemFont.new()
	f.font_names = PackedStringArray(names)
	f.font_weight = weight
	f.font_stretch = stretch
	f.font_italic = slanted
	return f


static func make_theme() -> Theme:
	var t := Theme.new()
	var sans := ["Bahnschrift", "Roboto Condensed", "Arial Narrow", "Noto Sans", "sans-serif"]
	var plain := _font(sans, 400, 87)
	var strong := _font(sans, 600, 87)
	var serif := _font(["Palatino Linotype", "Georgia", "Noto Serif", "serif"])
	var slanted := _font(["Palatino Linotype", "Georgia", "Noto Serif", "serif"], 400, 100, true)
	t.default_font = plain
	t.default_font_size = 17
	t.set_color("font_color", "Label", TEXT)
	for v in [["Title", serif, 38, GOLD], ["Motto", slanted, 20, GOLD], ["Heading", strong, 23, CREAM], ["Section", strong, 16, GOLD], ["Kicker", strong, 14, GOLD],
			["Strong", strong, 17, TEXT], ["Big", strong, 25, TEXT], ["Muted", plain, 15, MUTED], ["Small", plain, 13, MUTED], ["Error", plain, 16, BAD], ["Warn", plain, 16, WARN]]:
		t.set_type_variation(v[0], "Label")
		t.set_font("font", v[0], v[1])
		t.set_font_size("font_size", v[0], v[2])
		t.set_color("font_color", v[0], v[3])
	var focus := frame(Color.TRANSPARENT, Color.TRANSPARENT, GOLD, 10)
	var looks := {  # normal: fill at the top, at the bottom, line, glow
		"Button": [Color("15304a"), Color("0c2135"), Color("3a627c"), Color.TRANSPARENT],
		"Primary": [Color("12707c"), Color("0a4654"), TEAL, Color(TEAL, 0.5)],
		"Chosen": [Color("145867"), Color("0c3a4a"), TEAL, Color(TEAL, 0.25)],
		"Quiet": [Color.TRANSPARENT, Color.TRANSPARENT, Color.TRANSPARENT, Color.TRANSPARENT]}
	for kind in looks:
		if kind != "Button":
			t.set_type_variation(kind, "Button")
		var k: Array = looks[kind]
		var quiet: bool = kind == "Quiet"
		t.set_stylebox("normal", kind, frame(k[0], k[1], k[2], 10, 6, Color.TRANSPARENT, k[3]))
		t.set_stylebox("hover", kind, frame(Color("1b4058") if quiet else k[0].lightened(0.1), Color("123249") if quiet else k[1].lightened(0.1), TEAL, 10, 6, Color.TRANSPARENT, Color(TEAL, 0.35)))
		t.set_stylebox("pressed", kind, frame(k[1], k[1].darkened(0.2), TEAL, 10, 6))
		t.set_stylebox("disabled", kind, frame(Color("0d1c29"), Color("0a1621"), Color("24394a"), 10, 6))
		t.set_stylebox("focus", kind, focus)
		t.set_color("font_color", kind, TEXT)
		t.set_color("font_hover_color", kind, Color.WHITE)
		t.set_color("font_disabled_color", kind, Color("7a8f9e"))
		t.set_color("icon_normal_color", kind, CREAM)
		t.set_color("icon_disabled_color", kind, Color("7a8f9e"))
		t.set_constant("h_separation", kind, 9)
		if kind in ["Primary", "Chosen"]:
			t.set_font("font", kind, strong)
	_flat_buttons(t, strong)
	t.set_stylebox("panel", "PanelContainer", frame(Color("0e2538f5"), Color("081726f7"), Color("4a6b7d"), 18, 10, Color("c9ae76")))
	t.set_type_variation("Card", "PanelContainer")
	t.set_stylebox("panel", "Card", frame(Color("17344cc0"), Color("0f273bc0"), Color("2f5268"), 11, 5))
	t.set_type_variation("CardOn", "PanelContainer")
	t.set_stylebox("panel", "CardOn", frame(Color("145060e0"), Color("0c3445e0"), TEAL, 11, 5, Color.TRANSPARENT, Color(TEAL, 0.35)))
	t.set_type_variation("Field", "PanelContainer")
	t.set_stylebox("panel", "Field", frame(Color("071421"), Color("0a1a29"), Color("3a627c"), 3, 5))
	t.set_type_variation("Rail", "PanelContainer")
	var rail := box(Color("071624f2"), Color("37596d"), 0, 0, 0)
	rail.border_width_right = 1
	t.set_stylebox("panel", "Rail", rail)
	t.set_type_variation("Strip", "PanelContainer")
	var strip := box(Color("0a1c2cfa"), Color("37596d"), 0, 0, 7)
	strip.border_width_bottom = 1
	strip.border_width_top = 1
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


## Buttons without a box of their own: tabs, the areas on the left, and the country's name.
static func _flat_buttons(t: Theme, strong: Font) -> void:
	var clear_box := func(color: Color, pad: float) -> StyleBoxFlat: return box(color, Color.TRANSPARENT, 0, 0, pad)
	for kind in ["Tab", "TabOn", "RailOff", "RailOn", "Country"]:
		t.set_type_variation(kind, "Button")
		t.set_font("font", kind, strong)
		t.set_font_size("font_size", kind, 18 if kind == "Country" else 15)
		t.set_color("font_color", kind, TEAL if kind == "TabOn" else TEXT)
		t.set_color("icon_normal_color", kind, TEAL if kind == "TabOn" else CREAM)
		t.set_constant("h_separation", kind, 8)
		var normal: StyleBox = clear_box.call(Color.TRANSPARENT, 8)
		if kind == "Tab":
			normal = frame(Color("12293da0"), Color("0b1d2ea0"), Color("2f5268"), 8, 5)
		elif kind == "TabOn":
			normal = frame(Color("145060"), Color("0c3040"), TEAL, 8, 5, Color.TRANSPARENT, Color(TEAL, 0.25))
		elif kind == "RailOff":
			normal.border_width_bottom = 1
			normal.border_color = Color("1f3d50")
		elif kind == "RailOn":
			normal = frame(Color("167a86d0"), Color("0c3d4ce0"), TEAL, 8, 0, Color.TRANSPARENT, Color(TEAL, 0.4))
		else:
			normal.border_width_bottom = 2
			normal.border_color = Color("5b8fae")
			normal.set_content_margin_all(6)
		var hover: StyleBox = clear_box.call(Color("1b405880"), 8)
		t.set_stylebox("normal", kind, normal)
		t.set_stylebox("hover", kind, normal if kind in ["TabOn", "RailOn"] else hover)
		t.set_stylebox("pressed", kind, hover)
		t.set_stylebox("focus", kind, frame(Color.TRANSPARENT, Color.TRANSPARENT, GOLD, 8, 0 if kind.begins_with("Rail") else 5))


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
	l.uppercase = kind in ["Heading", "Section", "Kicker"]
	if wrap:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return l


static func button(text: String, action: Callable, kind := "Button") -> Button:
	var b := Button.new()
	b.text = text.to_upper() if kind in ["Primary", "Tab", "TabOn"] else text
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


## A button made of other controls, such as a line of a table.
static func tile(inside: Control, action: Callable, id: String, on := false, high := 52.0) -> Button:
	var b := button("", action, "Chosen" if on else "Button")
	b.name = id
	b.custom_minimum_size.y = high
	inside.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT, Control.PRESET_MODE_MINSIZE, 10)
	inside.offset_top = 4
	inside.offset_bottom = -4
	for c in inside.find_children("*", "Control", true, false) + [inside]:
		c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(inside)
	return b


## A small framed word, such as the state of a market.
static func chip(text: String, color: Color) -> PanelContainer:
	var l := label(text, "Small")
	l.uppercase = true
	l.add_theme_color_override("font_color", color)
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", frame(Color(color, 0.16), Color(color, 0.1), Color(color, 0.6), 4, 3))
	p.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	p.add_child(l)
	return p


## One important number on a card.
static func stat(name: String, value: String, about := "", color := MUTED, beside: Control = null) -> PanelContainer:
	var number := row([label(value, "Big")], 10)
	if beside:
		number.add_child(beside)
	var parts := column([label(name, "Muted"), number], 1)
	if about:
		var l := label(about, "Muted", true)
		l.add_theme_color_override("font_color", color)
		parts.add_child(l)
	var p := panel(parts, "Card")
	p.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	return p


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
