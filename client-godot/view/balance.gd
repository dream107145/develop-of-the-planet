extends Control
## Lots offered against lots wanted, as a row of small blocks.
const UI := preload("res://ui.gd")
const BLOCKS := 16
var offered: float
var wanted: float


func _init(of_offered: float, of_wanted: float) -> void:
	offered = of_offered
	wanted = of_wanted
	custom_minimum_size = Vector2(140, 14)
	tooltip_text = "%s lots offered, %s lots wanted" % [UI.number(offered), UI.number(wanted)]


func _draw() -> void:
	var step := size.x / BLOCKS
	var blue := 0
	var red := 0
	if offered + wanted > 0:
		blue = roundi(BLOCKS * offered / (offered + wanted))
		if offered > 0:
			blue = maxi(1, blue)
		if wanted > 0:
			blue = mini(BLOCKS - 1, blue)
		red = BLOCKS - blue
	for n in BLOCKS:
		draw_rect(Rect2(n * step, 0, step - 2, size.y), UI.BLUE if n < blue else Color("d9534f") if red else Color("24394a"))
