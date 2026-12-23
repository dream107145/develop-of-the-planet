extends Control
## A percentage bar. The number is always written beside it by the caller.
const UI := preload("res://ui.gd")
var percent := 0.0
var fixed := Color.TRANSPARENT


func _init(value: float, always := Color.TRANSPARENT) -> void:
	percent = value
	fixed = always
	custom_minimum_size = Vector2(90, 9)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_SHRINK_CENTER


static func color(value: float) -> Color:
	return UI.GOOD if value >= 90 else UI.WARN if value >= 60 else UI.BAD


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color("0a1722"))
	draw_rect(Rect2(Vector2.ZERO, size), Color("24485e"), false, 1)
	var full := fixed if fixed.a > 0 else color(percent)
	var wide := (size.x - 2) * clampf(percent, 0, 100) / 100
	if wide < 1:
		return
	var points := PackedVector2Array([Vector2(1, 1), Vector2(1 + wide, 1), Vector2(1 + wide, size.y - 1), Vector2(1, size.y - 1)])
	draw_polygon(points, PackedColorArray([full.darkened(0.45), full, full, full.darkened(0.45)]))
