extends Control
## A percentage as a ring. The number is written beside it by the caller.
const UI := preload("res://ui.gd")
var percent := 0.0


func _init(value: float, wide := 30.0) -> void:
	percent = value
	custom_minimum_size = Vector2(wide, wide)
	size_flags_vertical = Control.SIZE_SHRINK_CENTER


func _draw() -> void:
	var r := minf(size.x, size.y) / 2 - 3
	draw_arc(size / 2, r, 0, TAU, 48, Color("1c3a4c"), 5, true)
	draw_arc(size / 2, r, -PI / 2, -PI / 2 + TAU * clampf(percent, 0.1, 100) / 100, 48, UI.TEAL if percent >= 60 else UI.WARN, 5, true)
