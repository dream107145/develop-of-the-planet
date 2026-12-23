extends Control
const UI := preload("res://ui.gd")
const Globe := preload("res://view/globe.gd")
const Flag := preload("res://view/flag.gd")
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


func top_strip(children: Array) -> Control:
	var strip := UI.panel(UI.row(children, 20), "Strip")
	put(strip, PRESET_TOP_WIDE, 0, 0, 0, 54)
	return strip


static func quality_word(percent: float) -> String:
	percent = roundf(percent)  # judge the number that is shown
	return "High" if percent >= 105 else "Average" if percent >= 95 else "Low"


static func planet_age(planet: Dictionary) -> String:
	return "Day %d" % (int(planet.minute) / 1440 + 1)
