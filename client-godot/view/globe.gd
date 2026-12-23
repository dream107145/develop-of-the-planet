extends ColorRect
## The real planet map wrapped around a ball. It turns slowly unless reduced motion is on.

var still := false
var _turn := 0.12


func _init() -> void:
	material = ShaderMaterial.new()
	material.shader = preload("res://shaders/globe.gdshader")
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func set_surface(texture: Texture2D) -> void:
	material.set_shader_parameter("surface", texture)
	visible = texture != null


func _process(delta: float) -> void:
	if not still:
		_turn = fmod(_turn + delta * 0.004, 1.0)
	material.set_shader_parameter("turn", _turn)
