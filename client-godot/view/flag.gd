extends Control
## A country's flag. `paint` can also draw it onto another canvas, such as the map.

const PATTERNS := ["bands", "columns", "cross", "diagonal", "plain"]
const EMBLEMS := ["star", "sun", "compass", "tree", "mountain", "wave", "none"]
var flag := {}:
	set(value):
		flag = value
		queue_redraw()


func _init(value := {}, width := 60.0) -> void:
	flag = value
	custom_minimum_size = Vector2(width, width * 0.62)
	size_flags_vertical = Control.SIZE_SHRINK_CENTER
	size_flags_horizontal = Control.SIZE_SHRINK_BEGIN


func _draw() -> void:
	paint(self, Rect2(Vector2.ZERO, size), flag)


static func paint(on: CanvasItem, r: Rect2, f: Dictionary) -> void:
	if f.is_empty():
		return
	var a := Color(f.colors[0])
	var b := Color(f.colors[1])
	on.draw_rect(r, a)
	match f.pattern:
		"bands":
			on.draw_rect(Rect2(r.position + Vector2(0, r.size.y / 3), Vector2(r.size.x, r.size.y / 3)), b)
		"columns":
			on.draw_rect(Rect2(r.position + Vector2(r.size.x / 3, 0), Vector2(r.size.x / 3, r.size.y)), b)
		"cross":
			var w := r.size.y * 0.24
			on.draw_rect(Rect2(r.position + Vector2(0, (r.size.y - w) / 2), Vector2(r.size.x, w)), b)
			on.draw_rect(Rect2(r.position + Vector2((r.size.x - w) / 2, 0), Vector2(w, r.size.y)), b)
		"diagonal":
			on.draw_colored_polygon([r.position + Vector2(r.size.x, 0), r.end, r.position + Vector2(0, r.size.y)], b)
	var c := r.get_center()
	var s := r.size.y * 0.27
	var ink := Color(f.colors[2])
	match f.emblem:
		"star":
			on.draw_colored_polygon(_star(c, s * 1.15, s * 0.46, 5), ink)
		"sun":
			on.draw_colored_polygon(_star(c, s * 1.2, s * 0.72, 12), ink)
		"compass":
			on.draw_colored_polygon(_star(c, s * 1.3, s * 0.3, 4), ink)
			on.draw_arc(c, s * 0.75, 0, TAU, 32, ink, maxf(1.0, s * 0.13), true)
		"tree":
			on.draw_colored_polygon([c + Vector2(0, -s * 1.2), c + Vector2(s * 0.8, s * 0.6), c + Vector2(-s * 0.8, s * 0.6)], ink)
			on.draw_rect(Rect2(c + Vector2(-s * 0.13, s * 0.6), Vector2(s * 0.26, s * 0.5)), ink)
		"mountain":
			on.draw_colored_polygon([c + Vector2(-s * 1.3, s * 0.8), c + Vector2(-s * 0.4, -s * 0.9), c + Vector2(0.1 * s, 0), c + Vector2(s * 0.5, -s * 0.4), c + Vector2(s * 1.3, s * 0.8)], ink)
		"wave":
			for n in 3:
				var line := PackedVector2Array()
				for x in 17:
					line.append(c + Vector2((x / 8.0 - 1) * s * 1.3, sin(x * PI / 4) * s * 0.17 + (n - 1) * s * 0.55))
				on.draw_polyline(line, ink, maxf(1.0, s * 0.2), true)
	on.draw_rect(r, Color(0, 0, 0, 0.55), false, 1.0)


static func _star(center: Vector2, outer: float, inner: float, points: int) -> PackedVector2Array:
	var out := PackedVector2Array()
	for n in points * 2:
		out.append(center + Vector2.UP.rotated(n * PI / points) * (outer if n % 2 == 0 else inner))
	return out
