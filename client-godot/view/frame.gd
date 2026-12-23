extends StyleBox
## The box of every panel and button: cut corners, a soft gradient, and gold brackets or a glow where wanted.

@export var top := Color.TRANSPARENT
@export var bottom := Color.TRANSPARENT
@export var line := Color.TRANSPARENT
@export var cut := 7.0
@export var bracket := Color.TRANSPARENT  # the corner pieces
@export var reach := 16.0  # how far they go along the sides
@export var glow := Color.TRANSPARENT


func _outline(r: Rect2, c: float) -> PackedVector2Array:
	var a := r.position
	var b := r.end
	return PackedVector2Array([Vector2(a.x + c, a.y), Vector2(b.x - c, a.y), Vector2(b.x, a.y + c), Vector2(b.x, b.y - c),
		Vector2(b.x - c, b.y), Vector2(a.x + c, b.y), Vector2(a.x, b.y - c), Vector2(a.x, a.y + c)])


func _draw(item: RID, rect: Rect2) -> void:
	if rect.size.x < 2 or rect.size.y < 2:
		return
	var c := minf(cut, minf(rect.size.x, rect.size.y) / 2)
	if glow.a > 0:
		for n in 4:
			var ring := _outline(rect.grow(1.0 + n * 1.5), c)
			ring.append(ring[0])
			RenderingServer.canvas_item_add_polyline(item, ring, PackedColorArray([Color(glow, glow.a * (0.42 - n * 0.1))]), 2.0, true)
	var points := _outline(rect.grow(-0.5), c)
	if top.a > 0 or bottom.a > 0:
		var colors := PackedColorArray()
		for p in points:
			colors.append(top.lerp(bottom, (p.y - rect.position.y) / rect.size.y))
		RenderingServer.canvas_item_add_polygon(item, points, colors)
	if line.a > 0:
		points.append(points[0])
		RenderingServer.canvas_item_add_polyline(item, points, PackedColorArray([line]), 1.0, true)
	if bracket.a > 0:
		var r := rect.grow(-0.5)
		for x in [0, 1]:
			for y in [0, 1]:
				var corner := Vector2(r.position.x + x * r.size.x, r.position.y + y * r.size.y)
				var way := Vector2(1 - 2 * x, 1 - 2 * y)
				RenderingServer.canvas_item_add_polyline(item, PackedVector2Array([corner + way * Vector2(c + reach, 0), corner + way * Vector2(c, 0),
					corner + way * Vector2(0, c), corner + way * Vector2(0, c + reach)]), PackedColorArray([bracket]), 2.0, true)
