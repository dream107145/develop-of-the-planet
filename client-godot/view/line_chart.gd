extends Control
## One line over days, with its range written on the left and the days below.
const UI := preload("res://ui.gd")
var days: Array
var values: Array
var write: Callable


func _init(at_days: Array, of_values: Array, format: Callable) -> void:
	days = at_days
	values = of_values
	write = format
	custom_minimum_size = Vector2(0, 118)


func _draw() -> void:
	var font := get_theme_default_font()
	var low: float = values.min()
	var high: float = values.max()
	if high - low < 0.001:
		low -= 1
		high += 1
	var area := Rect2(104, 8, size.x - 118, size.y - 34)
	for part in [0.0, 0.5, 1.0]:
		var y: float = area.end.y - part * area.size.y
		draw_line(Vector2(area.position.x, y), Vector2(area.end.x, y), Color("24485e"), 1)
		draw_string(font, Vector2(0, y + 5), write.call(lerpf(low, high, part)), HORIZONTAL_ALIGNMENT_RIGHT, 96, 13, UI.MUTED)
	var line := PackedVector2Array()
	for n in values.size():
		line.append(Vector2(area.position.x + area.size.x * n / maxf(1, values.size() - 1), area.end.y - (values[n] - low) / (high - low) * area.size.y))
	draw_polyline(line, UI.TEAL, 2.0, true)
	draw_circle(line[-1], 4, UI.TEAL, true, -1, true)
	draw_string(font, Vector2(area.position.x, size.y - 6), "Day %d" % days[0], HORIZONTAL_ALIGNMENT_LEFT, 90, 13, UI.MUTED)
	draw_string(font, Vector2(area.end.x - 90, size.y - 6), "Day %d" % days[-1], HORIZONTAL_ALIGNMENT_RIGHT, 90, 13, UI.MUTED)
