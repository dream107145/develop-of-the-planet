extends Control
## Shows the 17 building types in 2.5D, with their level, work in progress and standstill.
## Eleven have pictures, made by scripts/cut_buildings.py from design/buildings. The others are drawn here.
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
	"construction": preload("res://art/buildings/construction.png"),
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
	var ground := Color("5d6a55") if kind != "farm" else Color("8f9a45")
	on.draw_colored_polygon(diamond(at + Vector2(0, u * 0.035), u), Color(0, 0, 0, 0.35))
	on.draw_colored_polygon(diamond(at, u), ground)
	if lvl > 0:  # an upgraded plot has a paved golden edge
		var edge := diamond(at, u * 0.97)
		edge.append(edge[0])
		on.draw_polyline(edge, UI.GOLD, u * 0.05, true)
	var up := 1.0 + 0.35 * lvl
	match kind:
		"housing_district":
			block(on, at, u, -0.42, -0.1, 0.42, 0.42, 0.34 * up, Color("c9b79a"), Color("9a5a44"))
			block(on, at, u, 0.1, -0.42, 0.42, 0.42, 0.24 * up, Color("d6cdb8"), Color("7c6a5a"))
			block(on, at, u, 0.05, 0.3, 0.46, 0.46, 0.2 * up, Color("cdbfa6"), Color("a56a4c"))
			block(on, at, u, 0.52, 0.05, 0.34, 0.34, 0.3 * up, Color("bfc7cc"), Color("66707a"))
		"farm":
			for n in 5:
				var a := at + Vector2((-0.36 + n * 0.16) * u, (-0.02 + n * 0.1 * FLAT - 0.08) * u)
				on.draw_line(a, a + Vector2(0.24, 0.24 * FLAT) * u * -1 + Vector2(0.24 * u, 0.36 * FLAT * u), Color("c9bc55"), u * 0.035, true)
			block(on, at, u, 0.42, -0.35, 0.44, 0.36, 0.17 * up, Color("a4493b"), Color("d8d2c4"))
			tank(on, at, u, 0.02, -0.55, 0.06, 0.26 * up, Color("c3c9cd"))
		"water_plant":
			tank(on, at, u, -0.4, 0.1, 0.17, 0.05, Color("4aa3c9"))
			tank(on, at, u, 0.15, 0.45, 0.17, 0.05, Color("4aa3c9"))
			block(on, at, u, 0.25, -0.3, 0.5, 0.5, 0.18 * up, Color("a9bccb"), Color("3e6d8c"))
		"renewable_power":
			for n in 2:
				block(on, at, u, -0.35 + n * 0.5, 0.35, 0.36, 0.5, 0.05, Color("2b4a7d"), Color("3b66ab"))
			for n in 2 + lvl:
				var base := at + Vector2(-0.2 + n * 0.22, -0.1 + n * 0.05) * u
				var hub := base + Vector2(0, -0.46 * u * up)
				on.draw_line(base, hub, Color("dfe6ea"), u * 0.025, true)
				for blade in 3:
					on.draw_line(hub, hub + Vector2.from_angle(TAU * blade / 3 + 0.5 + n) * u * 0.17, Color.WHITE, u * 0.022, true)
		"warehouse":
			block(on, at, u, 0.0, -0.25, 1.1, 0.5, 0.18 * up, Color("a7b0b6"), Color("6f7f8c"))
			block(on, at, u, 0.0, 0.38, 1.1, 0.42, 0.16 * up, Color("b5a88c"), Color("8a7b5c"))
		"transport_terminal":
			block(on, at, u, -0.2, -0.4, 0.9, 0.4, 0.2 * up, Color("9fb0bb"), Color("44667c"))
			for n in 4:
				block(on, at, u, -0.4 + n * 0.28, 0.35, 0.22, 0.42, 0.1, [Color("c4603f"), Color("3f7fb5"), Color("d9a23b"), Color("5b9a5f")][n])
			var foot := at + Vector2(0.16, 0.02) * u
			on.draw_line(foot, foot + Vector2(0, -0.44 * u * up), Color("e0b040"), u * 0.03, true)
			on.draw_line(foot + Vector2(-0.24, -0.42 * up) * u, foot + Vector2(0.14, -0.42 * up) * u, Color("e0b040"), u * 0.03, true)
		"clinic":
			block(on, at, u, 0, 0, 0.9, 0.62, 0.26 * up, Color("e9edf0"), Color("c8d3da"))
			var c := at + Vector2(0, -0.27 * u * up)
			on.draw_rect(Rect2(c - Vector2(0.03, 0.1) * u, Vector2(0.06, 0.2) * u), Color("1f9d63"))
			on.draw_rect(Rect2(c - Vector2(0.1, 0.03) * u, Vector2(0.2, 0.06) * u), Color("1f9d63"))
		"education_center":
			block(on, at, u, 0, 0, 0.95, 0.55, 0.22 * up, Color("d9c39a"), Color("8c4b3a"))
			block(on, at, u, 0, 0, 0.26, 0.26, 0.38 * up, Color("e6d7b8"), Color("8c4b3a"))
			on.draw_line(at + Vector2(0, -0.36 * up) * u, at + Vector2(0, -0.6 * up) * u, Color("dfe6ea"), u * 0.018)
			on.draw_rect(Rect2(at + Vector2(0, -0.6 * up) * u, Vector2(0.13, 0.08) * u), UI.GOLD)
		"timber_mill":
			block(on, at, u, 0.1, -0.3, 0.8, 0.45, 0.2 * up, Color("a67c4f"), Color("5f7d4a"))
			for n in 4:
				var y := 0.1 + n * 0.055
				on.draw_line(at + Vector2(-0.24 + n * 0.05, y) * u, at + Vector2(0.06 + n * 0.05, y + 0.02) * u, Color("7a5230").lightened(0.1 * (n % 2)), u * 0.05, true)
		"quarry":
			on.draw_colored_polygon(diamond(at + Vector2(-0.06, 0.02) * u, u * 0.62), Color("8f979c"))
			on.draw_colored_polygon(diamond(at + Vector2(-0.06, 0.06) * u, u * 0.42), Color("6c7479"))
			block(on, at, u, 0.55, -0.1, 0.3, 0.3, 0.24 * up, Color("b8bfc3"), DARK)
		"iron_mine":
			on.draw_colored_polygon(diamond(at + Vector2(-0.12, 0.08) * u, u * 0.44), Color("6b4636"))
			block(on, at, u, 0.45, 0.0, 0.42, 0.42, 0.16 * up, Color("9a8a80"), Color("7b4434"))
			var top := at + Vector2(-0.06, -0.46 * up) * u
			for x in [-0.2, 0.08]:
				on.draw_line(at + Vector2(x, 0.04) * u, top, Color("d0d5d8"), u * 0.028, true)
			on.draw_circle(top, u * 0.05, Color("c4603f"), true, -1, true)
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
		"machine_factory":
			for n in 3:
				block(on, at, u, -0.36 + n * 0.36, 0, 0.32, 0.9, (0.17 + 0.05 * (n % 2)) * up, Color("8ea3b0"), Color("3f7f97") if n % 2 else Color("5c6d78"))
			tank(on, at, u, 0.5, -0.5, 0.045, 0.42 * up, DARK)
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
