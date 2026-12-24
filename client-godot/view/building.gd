extends Control
## Shows the 17 building types in 2.5D, with their level, work in progress and standstill.
## The pictures come from design/buildings (scripts/cut_buildings.py) or are rendered (scripts/draw_buildings.py).
## As a control it is one picture for panels; `paint` draws anywhere, for example on the map.

const UI := preload("res://ui.gd")
const PICTURES := {
	"housing_district": preload("res://art/buildings/housing_district.png"), "farm": preload("res://art/buildings/farm.png"),
	"water_plant": preload("res://art/buildings/water_plant.png"), "renewable_power": preload("res://art/buildings/renewable_power.png"),
	"timber_mill": preload("res://art/buildings/timber_mill.png"), "quarry": preload("res://art/buildings/quarry.png"),
	"iron_mine": preload("res://art/buildings/iron_mine.png"), "machine_factory": preload("res://art/buildings/machine_factory.png"),
	"education_center": preload("res://art/buildings/education_center.png"), "clinic": preload("res://art/buildings/clinic.png"),
	"fuel_works": preload("res://art/buildings/fuel_works.png"), "steel_mill": preload("res://art/buildings/steel_mill.png"),
	"cement_mill": preload("res://art/buildings/cement_mill.png"), "medicine_lab": preload("res://art/buildings/medicine_lab.png"),
	"consumer_workshop": preload("res://art/buildings/consumer_workshop.png"),
	"warehouse": preload("res://art/buildings/warehouse.png"), "park": preload("res://art/buildings/park.png"),
	"construction": preload("res://art/buildings/construction.png"), "transport_terminal": preload("res://art/buildings/transport_terminal.png"),
	"car_park": preload("res://art/buildings/car_park.png"), "square": preload("res://art/buildings/square.png"),
	"town": preload("res://art/buildings/square.png"),
}
const FLAT := 0.56  # how much depth is flattened, as in the server's town plan
var type := ""
var level := 0


func _init(which: String, at_level := 0, wide := 64.0) -> void:
	type = which
	level = at_level
	custom_minimum_size = Vector2(wide, wide * 0.86)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


func _draw() -> void:
	paint(self, type, level, Vector2(size.x / 2, size.y * 0.66), size.x * 0.94)


static func diamond(at: Vector2, wide: float) -> PackedVector2Array:
	var h := wide * FLAT / 2
	return PackedVector2Array([at + Vector2(-wide / 2, 0), at + Vector2(0, -h), at + Vector2(wide / 2, 0), at + Vector2(0, h)])


static func paint(on: CanvasItem, kind: String, lvl: int, at: Vector2, u: float) -> void:
	var edge := diamond(at + Vector2(0, u * 0.01), u * 1.02)
	on.draw_colored_polygon(edge, Color(0, 0, 0, 0.30))
	on.draw_texture_rect(PICTURES[kind], Rect2(at - Vector2(u / 2, u * 2 / 3), Vector2(u, u)), false)
	if lvl > 0:  # an upgraded plot has a golden edge in front
		on.draw_polyline([edge[0], edge[3], edge[2]], UI.GOLD, u * 0.035, true)
		paint_level(on, at, u, lvl + 1)


## A golden badge with the level, so that an upgrade can be seen from far away.
static func paint_level(on: CanvasItem, at: Vector2, u: float, number: int) -> void:
	var c := at + Vector2(-0.3, -0.36) * u
	on.draw_circle(c, u * 0.19, Color("07131f"), true, -1, true)
	on.draw_circle(c, u * 0.16, UI.GOLD, true, -1, true)
	var points := maxi(6, roundi(u * 0.26))
	on.draw_string(ThemeDB.fallback_font, c + Vector2(-u * 0.15, points * 0.36), str(number), HORIZONTAL_ALIGNMENT_CENTER, u * 0.3, points, Color("07131f"))


## A building site, or scaffolding and a crane around a building that is being upgraded. `Plots` adds the progress bar.
static func paint_work(on: CanvasItem, at: Vector2, u: float, share: float, fresh: bool) -> void:
	if fresh:
		paint(on, "construction", 0, at, u)
	else:
		_paint_scaffold(on, at, u, share)


static func _paint_scaffold(on: CanvasItem, at: Vector2, u: float, share: float) -> void:
	var pole := Color("e7b84a")
	var h := 0.16 + 0.24 * share
	for spot in diamond(at, u * 0.66):
		on.draw_line(spot, spot + Vector2(0, -h * u), pole, u * 0.022, true)
	for step in 2:
		var ring := diamond(at + Vector2(0, -h * u * (step + 1) / 2), u * 0.66)
		ring.append(ring[0])
		on.draw_polyline(ring, pole, u * 0.018, true)
	var foot := at + Vector2(0.3, 0.02) * u
	on.draw_line(foot, foot + Vector2(0, -0.66 * u), Color("ff9f43"), u * 0.032, true)
	on.draw_line(foot + Vector2(-0.42, -0.62) * u, foot + Vector2(0.12, -0.62) * u, Color("ff9f43"), u * 0.028, true)
	on.draw_line(foot + Vector2(-0.34, -0.62) * u, foot + Vector2(-0.34, -0.4) * u, Color("dfe6ea"), u * 0.012, true)


static func paint_stop(on: CanvasItem, at: Vector2, u: float) -> void:
	var c := at + Vector2(0.28, -0.42) * u
	var r := u * 0.15
	on.draw_colored_polygon([c + Vector2(0, -r * 1.25), c + Vector2(r * 1.2, r * 0.85), c + Vector2(-r * 1.2, r * 0.85)], Color("07131f"))
	on.draw_colored_polygon([c + Vector2(0, -r), c + Vector2(r * 0.95, r * 0.68), c + Vector2(-r * 0.95, r * 0.68)], UI.WARN)
	on.draw_line(c + Vector2(0, -r * 0.45), c + Vector2(0, r * 0.18), Color("07131f"), r * 0.22)
	on.draw_circle(c + Vector2(0, r * 0.45), r * 0.13, Color("07131f"))
