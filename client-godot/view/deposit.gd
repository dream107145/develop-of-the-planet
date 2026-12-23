extends Control
## One deposit sign, for panels and legends.
const MapView := preload("res://view/map_view.gd")
var kind := ""


func _init(which: String) -> void:
	kind = which
	custom_minimum_size = Vector2(24, 24)


func _draw() -> void:
	MapView.mark(self, kind, size / 2, 9.5)
