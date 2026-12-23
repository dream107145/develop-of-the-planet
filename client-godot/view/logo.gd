extends Control
## The name of the game, with a small planet rising behind it.
const UI := preload("res://ui.gd")
const LINES := [["Develop", 66, Vector2(0, 74)], ["of the", 40, Vector2(48, 136)], ["Planet", 66, Vector2(152, 144)]]
const LANDS := [  # outlines around the middle of the ball
	[-30, -38, -18, -44, -8, -40, -12, -32, -4, -28, -14, -20, -20, -26, -30, -22, -38, -28],
	[4, -42, 16, -46, 30, -38, 40, -28, 46, -14, 38, -16, 32, -8, 26, -16, 18, -12, 12, -20, 4, -22, 8, -32],
	[2, -10, 14, -12, 26, -4, 36, 0, 30, 10, 28, 22, 20, 34, 14, 30, 14, 16, 4, 10, -2, 0],
	[42, 14, 48, 12, 46, 24, 40, 28],
	[-34, 0, -24, 2, -18, 12, -24, 24, -30, 34, -34, 22, -40, 10]]
var _font := FontVariation.new()


func _init(share := 1.0) -> void:
	var base := SystemFont.new()
	base.font_names = PackedStringArray(["Palatino Linotype", "Georgia", "Noto Serif", "serif"])
	base.font_weight = 700
	base.font_italic = true
	_font.base_font = base
	custom_minimum_size = Vector2(400, 172) * share
	mouse_filter = MOUSE_FILTER_IGNORE


func _draw() -> void:
	var share := custom_minimum_size.x / 400.0
	draw_set_transform(Vector2.ZERO, 0, Vector2(share, share))
	var ball := Vector2(318, 66)
	draw_circle(ball, 58, Color("0c2338"), true, -1, true)
	for n in 5:  # a lit edge on the right
		draw_arc(ball, 57.0 - n, -1.3 + n * 0.12, 1.7 - n * 0.12, 40, Color(UI.GOLD, 0.8 - n * 0.16), 1.6, true)
	for land in LANDS:
		var points := PackedVector2Array()
		for n in range(0, land.size(), 2):
			points.append(ball + Vector2(land[n], land[n + 1]))
		draw_colored_polygon(points, Color("8a7a5a"))
	draw_arc(Vector2(190, 210), 205, -2.12, -0.98, 60, Color(UI.GOLD, 0.75), 2, true)
	draw_line(Vector2(330, 128), Vector2(400, 124), Color(UI.GOLD, 0.7), 1.5, true)
	for l in LINES:
		draw_string_outline(_font, l[2] + Vector2(2, 3), l[0], HORIZONTAL_ALIGNMENT_LEFT, -1, l[1], 8, Color("05101a"))
		draw_string(_font, l[2] + Vector2(0, 2), l[0], HORIZONTAL_ALIGNMENT_LEFT, -1, l[1], Color("9a7f55"))
		draw_string(_font, l[2], l[0], HORIZONTAL_ALIGNMENT_LEFT, -1, l[1], Color("f3e6cb"))
