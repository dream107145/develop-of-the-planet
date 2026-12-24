extends Control
## Shows the 17 building types in 2.5D, with their level, work in progress and standstill.
## Twelve have pictures, made by scripts/cut_buildings.py from design/buildings. The others are drawn here.
## As a control it is one picture for panels; `paint` draws anywhere, for example on the map.

const UI := preload("res://ui.gd")
const WALL := Color("b9b2a3")
const DARK := Color("4c545c")
const PICTURES := {
	"housing_district": preload("res://art/buildings/housing_district.png"), "farm": preload("res://art/buildings/farm.png"),
	"water_plant": preload("res://art/buildings/water_plant.png"), "renewable_power": preload("res://art/buildings/renewable_power.png"),
	"timber_mill": preload("res://art/buildings/timber_mill.png"), "quarry": preload("res://art/buildings/quarry.png"),
	"iron_mine": preload("res://art/buildings/iron_mine.png"), "machine_factory": preload("res://art/buildings/machine_factory.png"),
	"education_center": preload("res://art/buildings/education_center.png"), "clinic": preload("res://art/buildings/clinic.png"),
	"warehouse": preload("res://art/buildings/warehouse.png"), "park": preload("res://art/buildings/park.png"),
	"construction": preload("res://art/buildings/construction.png"), "transport_terminal": preload("res://art/buildings/transport_terminal.png"),
	"car_park": preload("res://art/buildings/car_park.png"), "square": preload("res://art/buildings/square.png"),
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


## A block standing on the ground. x and y are its middle and w, d, h its size, all as shares of the plot.
static func block(on: CanvasItem, at: Vector2, u: float, x: float, y: float, w: float, d: float, h: float, color: Color, roof := Color.TRANSPARENT) -> void:
	var middle := at + Vector2((x - y) * u / 2, (x + y) * u / 2 * FLAT)
	var right := Vector2(w, w * FLAT) * u / 4
	var left := Vector2(-d, d * FLAT) * u / 4
	var up := Vector2(0, -h * u)
	var low := middle + right + left
	var side_r := middle + right - left
	var side_l := middle - right + left
	on.draw_colored_polygon([low, side_r, side_r + up, low + up], color.darkened(0.18))
	on.draw_colored_polygon([low, side_l, side_l + up, low + up], color.darkened(0.42))
	var top := roof if roof.a > 0 else color.lightened(0.12)
	on.draw_colored_polygon([low + up, side_r + up, middle - right - left + up, side_l + up], top)


static func tank(on: CanvasItem, at: Vector2, u: float, x: float, y: float, r: float, h: float, color: Color) -> void:
	var c := at + Vector2((x - y) * u / 2, (x + y) * u / 2 * FLAT)
	var w := r * u
	_oval(on, c, w, color.darkened(0.35))
	on.draw_rect(Rect2(c.x - w, c.y - h * u, w * 2, h * u), color.darkened(0.2))
	on.draw_rect(Rect2(c.x - w, c.y - h * u, w * 0.7, h * u), color.darkened(0.4))
	_oval(on, c + Vector2(0, -h * u), w, color.lightened(0.15))


static func _oval(on: CanvasItem, c: Vector2, w: float, color: Color) -> void:
	on.draw_set_transform(c, 0, Vector2(1, FLAT))
	on.draw_circle(Vector2.ZERO, w, color)
	on.draw_set_transform(Vector2.ZERO)


static func paint(on: CanvasItem, kind: String, lvl: int, at: Vector2, u: float) -> void:
	if PICTURES.has(kind):
		var edge := diamond(at + Vector2(0, u * 0.01), u * 1.02)
		on.draw_colored_polygon(edge, Color(0, 0, 0, 0.30))
		on.draw_texture_rect(PICTURES[kind], Rect2(at - Vector2(u / 2, u * 2 / 3), Vector2(u, u)), false)
		if lvl > 0:  # an upgraded plot has a golden edge in front
			on.draw_polyline([edge[0], edge[3], edge[2]], UI.GOLD, u * 0.035, true)
			paint_level(on, at, u, lvl + 1)
		return
	on.draw_colored_polygon(diamond(at + Vector2(0, u * 0.035), u), Color(0, 0, 0, 0.35))
	on.draw_colored_polygon(diamond(at, u), Color("5d6a55"))
	if lvl > 0:  # an upgraded plot has a paved golden edge
		var edge := diamond(at, u * 0.97)
		edge.append(edge[0])
		on.draw_polyline(edge, UI.GOLD, u * 0.05, true)
	var up := 1.0 + 0.35 * lvl
	match kind:
		"fuel_works":
			tank(on, at, u, 0.4, -0.2, 0.13, 0.17 * up, Color("cfd4d8"))
			tank(on, at, u, 0.45, 0.35, 0.11, 0.14 * up, Color("cfd4d8"))
			var peak := at + Vector2(-0.17, -0.44 * up) * u
			for x in [-0.3, -0.04]:
				on.draw_line(at + Vector2(x, 0.06) * u, peak, Color("2f3a44"), u * 0.03, true)
			on.draw_line(at + Vector2(-0.25, -0.12) * u, at + Vector2(-0.09, -0.12) * u, Color("2f3a44"), u * 0.025, true)
		"steel_mill":
			block(on, at, u, 0.05, 0.2, 1.05, 0.5, 0.2 * up, Color("8a6a5a"), Color("5b4a44"))
			for n in 2 + lvl:
				tank(on, at, u, -0.35 + n * 0.3, -0.45, 0.045, 0.5 * up, Color("a5533f"))
			on.draw_circle(at + Vector2(-0.18, 0.07) * u, u * 0.055, Color("ff9a3c"), true, -1, true)
		"cement_mill":
			for n in 3 + lvl:
				tank(on, at, u, -0.45 + n * 0.28, -0.25, 0.085, 0.34 * up, Color("cfcabd"))
			block(on, at, u, 0.1, 0.35, 0.8, 0.36, 0.15 * up, WALL, Color("8d8778"))
		"medicine_lab":
			block(on, at, u, -0.1, 0, 0.8, 0.6, 0.22 * up, Color("e4ecec"), Color("4fae9b"))
			tank(on, at, u, 0.6, -0.1, 0.09, 0.3 * up, Color("8fd3c5"))
		"consumer_workshop":
			block(on, at, u, 0, -0.15, 0.9, 0.6, 0.25 * up, Color("a85b43"), Color("6d5a52"))
			for n in 3:
				block(on, at, u, -0.3 + n * 0.32, 0.6, 0.2, 0.2, 0.09, Color("d9a75c"))
	if lvl > 0:
		paint_level(on, at, u, lvl + 1)


## A golden badge with the level, so that an upgrade can be seen from far away.
static func paint_level(on: CanvasItem, at: Vector2, u: float, number: int) -> void:
	var c := at + Vector2(-0.3, -0.36) * u
	on.draw_circle(c, u * 0.19, Color("07131f"), true, -1, true)
	on.draw_circle(c, u * 0.16, UI.GOLD, true, -1, true)
	var points := maxi(6, roundi(u * 0.26))
	on.draw_string(ThemeDB.fallback_font, c + Vector2(-u * 0.15, points * 0.36), str(number), HORIZONTAL_ALIGNMENT_CENTER, u * 0.3, points, Color("07131f"))


## A building site, or scaffolding and a crane around a building that is being upgraded, and a progress bar.
static func paint_work(on: CanvasItem, at: Vector2, u: float, share: float, fresh: bool) -> void:
	if fresh:
		paint(on, "construction", 0, at, u)
	else:
		_paint_scaffold(on, at, u, share)
	var bar := Rect2(at + Vector2(-0.36, 0.2) * u, Vector2(0.72, 0.09) * u)
	on.draw_rect(bar.grow(u * 0.015), Color("07131f"))
	on.draw_rect(Rect2(bar.position, Vector2(bar.size.x * share, bar.size.y)), UI.TEAL)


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
