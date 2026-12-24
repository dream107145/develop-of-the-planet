extends Control
const UI := preload("res://ui.gd")
const Globe := preload("res://view/globe.gd")
const Flag := preload("res://view/flag.gd")
const Icons := preload("res://view/icons.gd")
const MapView := preload("res://view/map_view.gd")
const Meter := preload("res://view/meter.gd")
const Deposit := preload("res://view/deposit.gd")
const LineChart := preload("res://view/line_chart.gd")
const BUILDINGS := {"farm": "Farming", "timber_mill": "Timber", "quarry": "Stone quarrying", "iron_mine": "Iron mining", "fuel_works": "Fuel extraction", "renewable_power": "Renewable power"}
const PROFILES := {"plains": "Plains", "mountain": "Mountains", "coast": "Coast"}
var app: Control
var args := {}


func put(c: Control, preset: LayoutPreset, left := 0.0, top := 0.0, right := 0.0, bottom := 0.0) -> Control:
	add_child(c)
	c.set_anchors_and_offsets_preset(preset)
	c.offset_left = left
	c.offset_top = top
	c.offset_right = right
	c.offset_bottom = bottom
	return c


## Free what never came on the screen, because the player left while it was loading.
static func drop(parts: Array) -> void:
	for part in parts:
		if part.get_parent() == null:
			part.queue_free()


func add_globe(planet: String, x: float, y: float, share: float) -> Control:
	var globe := Globe.new()
	globe.still = app.reduced_motion
	globe.set_surface(app.globes.get(planet))
	add_child(globe)
	var place := func():
		var wide: float = size.y * share * 1.25
		globe.size = Vector2(wide, wide)
		globe.position = Vector2(size.x * x, size.y * y) - globe.size / 2
	resized.connect(place)
	place.call()
	return globe


## A line to type in, with a picture in front of it.
static func field(icon: String, line: LineEdit) -> PanelContainer:
	for state in ["normal", "focus"]:
		line.add_theme_stylebox_override(state, UI.box(Color.TRANSPARENT, Color.TRANSPARENT, 0, 0, 8))
	var picture := Icons.icon(icon, UI.MUTED, 18)
	var box := UI.panel(UI.row([picture, UI.grow(line)], 4), "Field")
	var look := func(on: bool):
		box.add_theme_stylebox_override("panel", UI.frame(Color("071421"), Color("0a1a29"), UI.GOLD if on else Color("3a627c"), 3, 5, Color.TRANSPARENT, Color(UI.GOLD, 0.25) if on else Color.TRANSPARENT))
		box.get_theme_stylebox("panel").content_margin_left = 12
	line.focus_entered.connect(look.bind(true))
	line.focus_exited.connect(look.bind(false))
	look.call(false)
	return box


static func with_icon(b: Button, icon: String, size := 20) -> Button:
	b.icon = Icons.texture(icon, size)
	b.add_theme_constant_override("icon_max_width", size)
	return b


func top_strip(children: Array) -> Control:
	var strip := UI.panel(UI.row(children, 20), "Strip")
	put(strip, PRESET_TOP_WIDE, 0, 0, 0, 54)
	return strip


static func quality_word(percent: float) -> String:
	percent = roundf(percent)  # judge the number that is shown
	return "High" if percent >= 105 else "Average" if percent >= 95 else "Low"


## What one planet hour takes in real time.
static func hour_takes(planet: Dictionary) -> String:
	var seconds := roundi(3600.0 / planet.get("speed", 1))
	return "one real hour" if seconds == 3600 else "one real minute" if seconds == 60 else "%d real minutes" % roundi(seconds / 60.0) if seconds >= 90 else "%d real seconds" % seconds


static func planet_age(planet: Dictionary) -> String:
	return "Day %d" % (int(planet.minute) / 1440 + 1)
