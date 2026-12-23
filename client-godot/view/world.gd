extends Node2D
## The planet's sea, land and borders in map units. Built once from the server's map.

const GROUND := {"g": "6f8f4f", "f": "3b6640", "d": "c6a871", "h": "8d825b", "m": "7d746c", "s": "c9d2d8"}
var data := {}
var borders: Array[PackedVector2Array] = []  # closed rings
var _shade := Node2D.new()


func _init(map: Dictionary) -> void:
	data = map
	var extent := Vector2(map.width, map.height)
	for region in map.regions:
		var ring := PackedVector2Array()
		for n in range(0, region.border.size(), 2):
			ring.append(Vector2(region.border[n], region.border[n + 1]))
		borders.append(ring)
	var textures := _textures()
	var sea := Polygon2D.new()
	var far := extent * 1.5  # keeps the view filled at the edges
	sea.polygon = [-far, Vector2(extent.x + far.x, -far.y), extent + far, Vector2(-far.x, extent.y + far.y)]
	sea.material = _material("res://shaders/sea.gdshader", "near_land", textures[1])
	add_child(sea)
	_shade.draw.connect(_draw_coast)
	add_child(_shade)
	var land_material := _material("res://shaders/land.gdshader", "ground", textures[0])
	for ring in borders:
		var land := Polygon2D.new()
		land.polygon = ring.slice(0, -1)
		land.material = land_material
		add_child(land)


func _material(path: String, texture_name: String, texture: Texture2D) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load(path)
	m.set_shader_parameter("extent", Vector2(data.width, data.height))
	m.set_shader_parameter(texture_name, texture)
	return m


func _draw_coast() -> void:
	for ring in borders:
		_shade.draw_polyline(ring, Color(0.45, 0.85, 0.9, 0.22), 26.0, true)
	for ring in borders:  # a dark lower edge makes the land look raised
		var low := PackedVector2Array()
		for point in ring:
			low.append(point + Vector2(0, 13))
		_shade.draw_colored_polygon(low.slice(0, -1), Color(0.03, 0.06, 0.08, 0.85))


## Ground colours with elevation in alpha, and how close the sea is to land. Odd rows sit half a cell to the right.
func _textures() -> Array:
	var columns: int = data.columns
	var rows: int = data.rows
	var width := columns * 2 + 1
	var ground := Image.create(width, rows, false, Image.FORMAT_RGBA8)
	var near := Image.create(width, rows, false, Image.FORMAT_L8)
	var colors := {}
	for letter in GROUND:
		colors[letter] = Color(GROUND[letter])
	var spread := []  # land pixels whose colour flows into the sea, so that coasts do not turn blue
	var known := {}
	for r in rows:
		for c in columns:
			var letter: String = data.terrain[r * columns + c]
			if not colors.has(letter):
				continue
			var color: Color = colors[letter]
			color.a = data.elevation[r * columns + c] / 99.0
			for half in 2:
				var at := Vector2i(c * 2 + r % 2 + half, r)
				ground.set_pixelv(at, color)
				near.set_pixelv(at, Color.WHITE)
				known[at] = color
				spread.append(at)
	for step in 9:
		var next := []
		for at in spread:
			for side in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
				var there: Vector2i = at + side
				if not known.has(there) and there.x >= 0 and there.y >= 0 and there.x < width and there.y < rows:
					known[there] = known[at]
					ground.set_pixelv(there, known[at])
					near.set_pixelv(there, Color.WHITE * (0.8 - step * 0.085))
					next.append(there)
		spread = next
	return [ImageTexture.create_from_image(ground), ImageTexture.create_from_image(near)]


## One picture of the whole planet, for the globe.
static func bake(map: Dictionary, host: Node) -> ImageTexture:
	var port := SubViewport.new()
	port.size = Vector2i(3072, roundi(3072.0 * map.height / map.width))
	port.render_target_update_mode = SubViewport.UPDATE_ONCE
	var world = load("res://view/world.gd").new(map)
	world.scale = Vector2.ONE * port.size.x / map.width
	port.add_child(world)
	host.add_child(port)
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var picture := port.get_texture().get_image()
	port.queue_free()
	if picture == null:  # without a graphics driver, as in headless runs
		return null
	picture.generate_mipmaps()
	return ImageTexture.create_from_image(picture)
