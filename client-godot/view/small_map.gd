extends Control
## The whole planet in a corner, with a frame around the part in view. Click or drag to go somewhere.

const UI := preload("res://ui.gd")
var map: Control
var picture: Texture2D


func _init(on: Control, planet: Texture2D) -> void:
	map = on
	picture = planet
	name = "SmallMap"
	custom_minimum_size = Vector2(250, 250.0 * map.world.data.height / map.world.data.width)
	mouse_default_cursor_shape = CURSOR_POINTING_HAND
	tooltip_text = "The whole planet. Click a place to go there."
	map.moved.connect(queue_redraw)


func _draw() -> void:
	draw_texture_rect(picture, Rect2(Vector2.ZERO, size), false)
	var k: float = size.x / map.world.data.width
	if map.mine >= 0:
		var ring := PackedVector2Array()
		for p in map.world.borders[map.mine]:
			ring.append(p * k)
		draw_polyline(ring, UI.GOLD, 1.5, true)
	var seen: Rect2 = map.in_view()
	draw_rect(Rect2(seen.position * k, seen.size * k).intersection(Rect2(Vector2.ZERO, size)).grow(-1), UI.TEAL, false, 2)
	draw_rect(Rect2(Vector2.ZERO, size), Color("3a627c"), false, 1)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT \
			or event is InputEventMouseMotion and event.button_mask & MOUSE_BUTTON_MASK_LEFT:
		map.go_to(event.position / size.x * map.world.data.width)
		accept_event()
