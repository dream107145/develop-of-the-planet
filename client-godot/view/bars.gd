extends Control
## Average price as a line and traded lots as bars, day by day.
const UI := preload("res://ui.gd")
var days: Array
var normal: float


func _init(of_days: Array, normal_price: float) -> void:
	days = of_days
	normal = normal_price
	custom_minimum_size = Vector2(0, 150)


func _draw() -> void:
	var font := get_theme_default_font()
	var prices := days.map(func(d): return d.price_minor)
	var low := minf(prices.min(), normal) * 0.97
	var high := maxf(prices.max(), normal) * 1.03
	var most: float = days.map(func(d): return d.lots).max()
	var area := Rect2(80, 8, size.x - 92, size.y - 34)
	var first: int = days[0].day
	var count := maxi(6, int(days[-1].day) - first)
	var spot := func(price: float) -> float: return area.end.y - (price - low) / (high - low) * area.size.y
	for price in [low, (low + high) / 2, high]:
		draw_line(Vector2(area.position.x, spot.call(price)), Vector2(area.end.x, spot.call(price)), Color("24485e"), 1)
		draw_string(font, Vector2(0, spot.call(price) + 5), UI.number(price / 100), HORIZONTAL_ALIGNMENT_RIGHT, 72, 13, UI.MUTED)
	draw_dashed_line(Vector2(area.position.x, spot.call(normal)), Vector2(area.end.x, spot.call(normal)), Color(UI.GOLD, 0.7), 1, 6)
	var step := area.size.x / (count + 1)
	var line := PackedVector2Array()
	for d in days:
		var x := area.position.x + (int(d.day) - first + 0.5) * step
		var tall: float = d.lots / most * area.size.y * 0.45
		draw_rect(Rect2(x - minf(step * 0.35, 14), area.end.y - tall, minf(step * 0.7, 28), tall), Color(UI.TEAL, 0.22))
		line.append(Vector2(x, spot.call(d.price_minor)))
	if line.size() > 1:
		draw_polyline(line, UI.TEAL, 2.0, true)
	for p in line:
		draw_circle(p, 3, UI.TEAL, true, -1, true)
	draw_string(font, Vector2(area.position.x, size.y - 6), "Day %d" % first, HORIZONTAL_ALIGNMENT_LEFT, 90, 13, UI.MUTED)
	draw_string(font, Vector2(area.end.x - 90, size.y - 6), "Day %d" % (first + count), HORIZONTAL_ALIGNMENT_RIGHT, 90, 13, UI.MUTED)
