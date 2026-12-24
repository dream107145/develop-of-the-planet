extends Node2D
## The planet's sea, land, rivers and plants in map units. The server's map says what lies where; `Relief` adds the natural detail.

signal shown_again  # the plants must be asked for once more

const Relief := preload("res://view/relief.gd")
const CLOSE := 96.0  # map units along one square of small plants
const CLOSE_UP := Vector2i(2048, 1280)  # pixels of the relief of the part in view
const FAR_TREES := 0.5  # from this zoom on, trees are drawn one by one
const NEAR_GRASS := 3.0
const FLAT := 0.56  # as in the server's town plan
var data := {}
var relief: Relief
var borders: Array[PackedVector2Array] = []  # closed rings
var rough: Array[PackedVector2Array] = []  # the same with fewer points, for far views
var bounds: Array[Rect2] = []
var land := Rect2()  # around all countries
var still := false:
	set(on):
		still = on
		for m in _moving:
			m.set_shader_parameter("moving", 0.0 if on else 1.0)
var _moving: Array[ShaderMaterial] = []
var _water: ShaderMaterial
var _look: ShaderMaterial
var _painter: ColorRect
var _port: SubViewport
var _close := Rect2()
var _waiting := {}
var _tree_look: ShaderMaterial
var _grass_look: ShaderMaterial
var _trees := {}  # chunk -> MultiMeshInstance2D
var _grass := {}
var _grass_wanted: Array = []
var _built := {}  # places of buildings, where nothing grows
var _quad: ArrayMesh


func _init(map: Dictionary) -> void:
	data = map
	relief = Relief.ready.get(map.planet_id)
	var extent := Vector2(map.width, map.height)
	for n in map.regions.size():
		var ring := relief.borders[n] if relief else Relief.bend(map.regions[n].border)
		borders.append(ring)
		var box := Rect2(ring[0], Vector2.ZERO)
		for p in ring:
			box = box.expand(p)
		bounds.append(box)
		var few := PackedVector2Array()
		for k in range(0, ring.size(), 8):
			few.append(ring[k])
		rough.append(few)
		land = box if n == 0 else land.merge(box)
	if relief == null or relief.ground == null:  # without a graphics driver there is nothing to show
		return
	var sea := Polygon2D.new()
	var far := extent * 1.5  # keeps the view filled at the edges
	sea.polygon = [-far, Vector2(extent.x + far.x, -far.y), extent + far, Vector2(-far.x, extent.y + far.y)]
	sea.material = _material("sea", {"near_land": relief.near, "coast": relief.coast, "extent": extent})
	add_child(sea)
	_moving.append(sea.material)
	var look := _material("land", {"relief": relief.ground, "coast": relief.coast, "extent": extent, "climate": relief.climate,
		"banks": relief.banks, "volcanoes": relief.eight()})
	_look = look
	_moving.append(look)
	for n in borders.size():
		var part := area(n)
		part.material = look
		add_child(part)
	_water = _material("river", {})
	_moving.append(_water)
	for river in relief.rivers:
		_add_mesh(_ribbon(river))
	for lake in relief.lakes:
		_add_mesh(_pool(lake))
	_quad = _square()
	_tree_look = _material("plants", {"atlas": Relief.atlas})
	_grass_look = _material("plants", {"atlas": Relief.atlas})
	_moving.append_array([_tree_look, _grass_look])


## Where a place on the ground appears; high ground rises on the screen.
func raised(at: Vector2) -> Vector2:
	return relief.raised(at) if relief else at


## A country's land as one node.
func area(slot: int) -> Polygon2D:
	var part := Polygon2D.new()
	part.polygon = borders[slot].slice(0, -1)
	return part


func _material(name: String, values: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = load("res://shaders/%s.gdshader" % name)
	for key in values:
		m.set_shader_parameter(key, values[key])
	return m


func _add_mesh(mesh: ArrayMesh) -> void:
	var node := MeshInstance2D.new()
	node.mesh = mesh
	node.material = _water
	add_child(node)


static func _way(v: Vector2) -> Color:
	return Color((v.x * 127 + 127) / 255, (v.y * 127 + 127) / 255, 0.7, 1)


static func _mesh(kind: Mesh.PrimitiveType, points: PackedVector2Array, uvs: PackedVector2Array, colors := PackedColorArray(), order := PackedInt32Array()) -> ArrayMesh:
	var parts := []
	parts.resize(Mesh.ARRAY_MAX)
	parts[Mesh.ARRAY_VERTEX] = points
	parts[Mesh.ARRAY_TEX_UV] = uvs
	if colors:
		parts[Mesh.ARRAY_COLOR] = colors
	if order:
		parts[Mesh.ARRAY_INDEX] = order
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(kind, parts)
	return mesh


func _ribbon(river: Dictionary) -> ArrayMesh:
	var points: PackedVector2Array = river.points
	var sides := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var gone := 0.0
	var last := points.size() - 1
	var mouth := last
	while river.to_sea and mouth > 0 and not relief.is_land(points[mouth]):
		mouth -= 1
	for n in points.size():
		# Seen from an angle: a river that runs from left to right looks narrower
		var way := ((points[mini(n + 1, last)] - points[maxi(n - 1, 0)]) / Vector2(1, FLAT)).normalized().orthogonal() * Vector2(1, FLAT)
		var here := relief.raised(points[n])
		if n:
			gone += points[n].distance_to(points[n - 1])
		for side in [-1, 1]:
			sides.append(here + way * side * river.widths[n])
			uvs.append(Vector2((side + 1) / 2.0, gone))
			var c := _way(way * side)
			if river.to_sea:
				c.a = 1.0 if n <= mouth else (last - n) / float(last - mouth)
			colors.append(c)
	return _mesh(Mesh.PRIMITIVE_TRIANGLE_STRIP, sides, uvs, colors)


func _pool(lake: Dictionary) -> ArrayMesh:
	var middle := relief.raised(lake.middle)
	var points := PackedVector2Array([middle])
	var uvs := PackedVector2Array([Vector2(0.5, 0)])
	var colors := PackedColorArray([_way(Vector2.ZERO)])
	var order := PackedInt32Array()
	var seed_ := int(lake.middle.x) * 7 + int(lake.middle.y)
	for n in 48:
		var t := n / 48.0 * TAU
		var r: float = lake.radius * (1 + 0.24 * sin(2 * t + seed_) + 0.13 * sin(3 * t + seed_ * 1.7) + 0.05 * sin(7 * t + seed_))
		var way := Vector2.from_angle(t)
		points.append(middle + way * r * Vector2(1.25, 0.7))
		uvs.append(Vector2(1, 3 * sin(t)))
		colors.append(_way(way))
		order.append_array([0, n + 1, (n + 1) % 48 + 1])
	for n in colors.size():
		colors[n].b = 0.93
	return _mesh(Mesh.PRIMITIVE_TRIANGLES, points, uvs, colors, order)


## The square a plant is painted on. Its foot is at the plant's place.
func _square() -> ArrayMesh:
	return _mesh(Mesh.PRIMITIVE_TRIANGLE_STRIP, [Vector2(-0.5, -0.88), Vector2(0.5, -0.88), Vector2(-0.5, 0.12), Vector2(0.5, 0.12)],
		[Vector2.ZERO, Vector2(1, 0), Vector2(0, 1), Vector2.ONE])


func _grow(list: PackedFloat32Array, look: ShaderMaterial, grass: bool) -> MultiMeshInstance2D:
	var many := MultiMesh.new()
	many.transform_format = MultiMesh.TRANSFORM_2D
	many.use_custom_data = true
	many.mesh = _quad
	var kept := list
	if _built:
		kept = PackedFloat32Array()
		for n in range(0, list.size(), 12):
			if not _built.has(Vector2i(Vector2(list[n + 3], list[n + 7]) / 10.0)):
				kept.append_array(list.slice(n, n + 12))
	many.instance_count = floori(kept.size() / 12.0)
	if kept:
		many.buffer = kept
	var node := MultiMeshInstance2D.new()
	node.multimesh = many
	node.material = look
	add_child(node)
	move_child(node, _plants_from() if grass else _plants_from() + _grass.size())
	return node


## Plants lie above the water and below everything that was added later, such as buildings.
func _plants_from() -> int:
	return 1 + borders.size() + relief.rivers.size() + relief.lakes.size()


## Keep plants off these places, which are in use.
func build_on(places: Array, roads: Array) -> void:
	var before := _built
	_built = {}
	for p in places:
		for y in range(-3, 4):
			for x in range(-4, 5):
				if absf(x) / 4.2 + absf(y) / 3.2 < 1:
					_built[Vector2i(p / 10.0) + Vector2i(x, y)] = true
	for line in roads:
		for p in line:
			for x in [-1, 0, 1]:
				for y in [0, 1]:  # a tree stands a little below its crown
					_built[Vector2i(p / 10.0) + Vector2i(x, y)] = true
	if before.hash() == _built.hash():
		return
	for list in [_trees, _grass]:
		for key in list:
			list[key].free()
		list.clear()
	shown_again.emit()


## Show the detail that fits the part of the planet in view.
func show_part(view: Rect2, zoom: float) -> void:
	if _water == null:
		return
	_water.set_shader_parameter("zoom", zoom)
	_paint_close(view, zoom)
	var trees := smoothstep(FAR_TREES, FAR_TREES * 1.5, zoom)
	_tree_look.set_shader_parameter("shown", trees)
	var area_ := view.grow_individual(10, 10, 10, 140 if zoom < 6 else 90)  # high ground appears further up
	var first := Vector2i((area_.position / Relief.CHUNK).floor())
	var some := Rect2i(first, Vector2i((area_.end / Relief.CHUNK).floor()) - first + Vector2i.ONE) if trees > 0 else Rect2i()
	for chunk in _trees.keys():
		if not some.grow(1).has_point(chunk):
			_trees[chunk].queue_free()
			_trees.erase(chunk)
	_waiting.clear()
	if trees > 0:
		for y in range(some.position.y, some.end.y):
			for x in range(some.position.x, some.end.x):
				if not _trees.has(Vector2i(x, y)):
					_waiting[Vector2i(x, y)] = true
					relief.ask(Vector2i(x, y))
	_grass_look.set_shader_parameter("shown", smoothstep(NEAR_GRASS, NEAR_GRASS * 1.35, zoom))
	_grass_wanted.clear()
	var low := Vector2i((view.position / CLOSE).floor())
	var high := Vector2i(((view.end + Vector2(0, 60)) / CLOSE).floor())
	var squares := Rect2i(low, high - low + Vector2i.ONE)
	for square in _grass.keys():
		if zoom < NEAR_GRASS or not squares.grow(1).has_point(square):
			_grass[square].queue_free()
			_grass.erase(square)
	if zoom >= NEAR_GRASS:
		for y in range(low.y, high.y + 1):
			for x in range(low.x, high.x + 1):
				if not _grass.has(Vector2i(x, y)):
					_grass_wanted.append(Vector2i(x, y))


## Paint the relief of the part in view again when the view leaves it or needs a finer one.
func _paint_close(view: Rect2, zoom: float) -> void:
	if zoom < 0.13 or not is_inside_tree():
		if _close.size.x:
			_close = Rect2()
			_look.set_shader_parameter("close_span", Vector2.ZERO)
		return
	if _close.encloses(view) and _close.size.x < view.size.x * 2.2:
		return
	if _port == null:
		_painter = relief.painter(Vector2(CLOSE_UP))
		_painter.material.set_shader_parameter("fine", 3)
		_port = SubViewport.new()
		_port.size = CLOSE_UP
		_port.use_hdr_2d = true
		_port.transparent_bg = true
		_port.disable_3d = true
		_port.add_child(_painter)
		add_child(_port)
		_look.set_shader_parameter("close_up", _port.get_texture())
	var wide := maxf(view.size.x * 1.3, view.size.y * 1.3 * CLOSE_UP.x / CLOSE_UP.y)
	var span := Vector2(wide, wide * CLOSE_UP.y / CLOSE_UP.x)
	_close = Rect2(view.get_center() - span / 2 + Vector2(0, minf(70, span.y * 0.1)), span)
	_painter.material.set_shader_parameter("from", _close.position)
	_painter.material.set_shader_parameter("span", span)
	_look.set_shader_parameter("close_from", _close.position)
	_look.set_shader_parameter("close_span", span)
	_port.render_target_update_mode = SubViewport.UPDATE_ONCE


func _process(_delta: float) -> void:
	var made := 0
	for chunk in _waiting.keys():
		if made < 4 and relief.answer(chunk):
			_waiting.erase(chunk)
			_trees[chunk] = _grow(relief.chunks[chunk], _tree_look, false)
			made += 1
	if relief and relief.chunks.size() > 300 and _waiting.is_empty():
		for chunk in relief.chunks.keys():
			if not _trees.has(chunk):
				relief.chunks.erase(chunk)
	if _grass_wanted:  # one square a frame keeps the movement smooth
		var square: Vector2i = _grass_wanted.pop_front()
		_grass[square] = _grow(relief.small_plants(square, CLOSE), _grass_look, true)


## A simple picture of a planet in no time, from the server's map alone.
static func sketch(map: Dictionary) -> ImageTexture:
	var colors := {"~": Color("0b2140"), "-": Color("14466a"), "f": Color("2a5227"), "d": Color("c79a5b"), "s": Color("dfe6ec"), "m": Color("77685a")}
	var picture := Image.create(int(map.columns), int(map.rows), false, Image.FORMAT_RGB8)
	for y in int(map.rows):
		for x in int(map.columns):
			picture.set_pixel(x, y, colors.get(map.terrain[y * int(map.columns) + x], Color("5d7a38")))
	picture.resize(1024, 512, Image.INTERPOLATE_CUBIC)
	picture.generate_mipmaps()
	return ImageTexture.create_from_image(picture)


## One picture of the whole planet, for the globe and the small map.
static func bake(map: Dictionary, host: Node) -> ImageTexture:
	await Relief.prepare(map, host)
	var port := SubViewport.new()
	port.size = Vector2i(3072, roundi(3072.0 * map.height / map.width))
	port.render_target_update_mode = SubViewport.UPDATE_ONCE
	var world = load("res://view/world.gd").new(map)
	world.scale = Vector2.ONE * port.size.x / map.width
	world.show_part(Rect2(0, 0, map.width, map.height), 0.1)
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
