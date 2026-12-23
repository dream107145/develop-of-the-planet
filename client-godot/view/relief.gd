extends RefCounted
## The natural detail of one planet: heights, coasts, rivers, lakes and plants.
## It is worked out once from the server's map, always with the same result, and has no effect on play.

const Sprites := preload("res://view/sprites.gd")
const WIDE := 4096  # pixels of the height picture
const STEP := 15.0  # map units between the places where water may flow
const TREES := 5.6  # and between the places where a tree may stand
const CHUNK := 400.0
const KEPT := 2  # planets in memory; each takes about 100 MB
static var ready := {}  # planet id -> relief
static var atlas: Texture2D
var size: Vector2
var cells: Texture2D  # forest, desert, snow and elevation as the server sent them
var inland: Texture2D
var near: Texture2D
var ground: Texture2D  # heights, forests, fields, dry or cold ground
var coast: Texture2D
var borders: Array[PackedVector2Array] = []  # closed rings with natural bends
var rivers: Array = []  # {points, widths, end}
var lakes: Array = []  # {middle, radius}
var chunks := {}  # Vector2i -> plants, 12 numbers each
var _ground: Image
var _land: Image
var _wet := {}
var _map: Dictionary


## Work it out for a map, or do nothing if that has been done. Takes one to three seconds.
static func prepare(map: Dictionary, host: Node) -> void:
	if ready.has(map.planet_id):
		return
	var made = load("res://view/relief.gd").new()
	await made._make(map, host)
	while ready.size() >= KEPT:
		ready.erase(ready.keys()[0])
	ready[map.planet_id] = made


static func forget() -> void:
	ready.clear()
	atlas = null


func _make(map: Dictionary, host: Node) -> void:
	_map = map
	size = Vector2(map.width, map.height)
	for region in map.regions:
		var ring := bend(region.border)
		if Geometry2D.triangulate_polygon(ring.slice(0, -1)).is_empty():  # a bend crossed another one
			ring = PackedVector2Array()
			for n in range(0, region.border.size(), 2):
				ring.append(Vector2(region.border[n], region.border[n + 1]))
		borders.append(ring)
	_read_cells()
	var paint := ColorRect.new()
	paint.material = ShaderMaterial.new()
	paint.material.shader = preload("res://shaders/height.gdshader")
	for value in [["cells", cells], ["inland", inland], ["extent", size]]:
		paint.material.set_shader_parameter(value[0], value[1])
	var high := roundi(WIDE * size.y / size.x)
	paint.size = Vector2(WIDE, high)
	var land := Node2D.new()
	land.scale = Vector2.ONE * WIDE / 2 / size.x
	for ring in borders:
		var part := Polygon2D.new()
		part.polygon = ring.slice(0, -1)
		land.add_child(part)
	var ports := [_port(host, paint, Vector2i(WIDE, high), true), _port(host, land, Vector2i(WIDE / 2, high / 2))]
	if atlas == null:
		ports.append(_port(host, Sprites.new(), Vector2i(Sprites.TILE * 8, Sprites.TILE * 2)))
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var pictures := ports.map(func(p): return p.get_texture().get_image())
	for p in ports:
		p.queue_free()
	if pictures[0] == null:  # without a graphics driver, as in headless runs
		return
	_ground = pictures[0]
	_land = pictures[1]
	var task := WorkerThreadPool.add_task(func():
		_ground.convert(Image.FORMAT_RGBAH)
		_land.convert(Image.FORMAT_L8)
		_find_water()
		_plant()
		_ground.generate_mipmaps()
		if pictures.size() > 2:
			pictures[2].generate_mipmaps())
	while not WorkerThreadPool.is_task_completed(task):
		await host.get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(task)
	ground = ImageTexture.create_from_image(_ground)
	var blurred: Image = _land.duplicate()
	blurred.resize(1024, high / 4, Image.INTERPOLATE_TRILINEAR)
	blurred.resize(512, high / 8, Image.INTERPOLATE_TRILINEAR)
	blurred.resize(2048, high / 2, Image.INTERPOLATE_CUBIC)
	coast = ImageTexture.create_from_image(blurred)
	if pictures.size() > 2:
		atlas = ImageTexture.create_from_image(pictures[2])


func _port(host: Node, what: CanvasItem, wide: Vector2i, exact := false) -> SubViewport:
	var port := SubViewport.new()
	port.size = wide
	port.use_hdr_2d = exact
	port.transparent_bg = true
	port.disable_3d = true
	if not exact:
		port.msaa_2d = Viewport.MSAA_4X
	port.render_target_update_mode = SubViewport.UPDATE_ONCE
	port.add_child(what)
	host.add_child(port)
	return port


## A border with small natural bends. Both neighbours get the same ones, whichever way they go round.
static func bend(flat: Array) -> PackedVector2Array:
	var ring := PackedVector2Array()
	for n in range(0, flat.size() - 2, 2):
		var a := Vector2(flat[n], flat[n + 1])
		var b := Vector2(flat[n + 2], flat[n + 3])
		var turned := a.x > b.x or (a.x == b.x and a.y > b.y)
		var line := [b, a] if turned else [a, b]
		var dice := int(line[0].x) * 73856093 ^ int(line[0].y) * 19349663 ^ int(line[1].x) * 83492791 ^ int(line[1].y) * 50331653
		for round in 3:
			var next := [line[0]]
			for k in line.size() - 1:
				dice = (dice * 1103515245 + 12345) & 0x7fffffff
				var way: Vector2 = line[k + 1] - line[k]
				next.append((line[k] + line[k + 1]) / 2 + way.orthogonal() * ((dice >> 8) % 1000 / 1000.0 - 0.5) * 0.34)
				next.append(line[k + 1])
			line = next
		if turned:
			line.reverse()
		for k in line.size() - 1:
			ring.append(line[k])
	ring.append(ring[0])
	return ring


## The server's cells as small pictures. Odd rows sit half a cell to the right.
func _read_cells() -> void:
	var columns: int = _map.columns
	var rows: int = _map.rows
	var width := columns * 2 + 1
	var kinds := Image.create(width, rows, false, Image.FORMAT_RGBA8)
	var shelf := Image.create(width, rows, false, Image.FORMAT_L8)
	var depth := Image.create(width, rows, false, Image.FORMAT_L8)
	var known := {}
	var spread := []
	var shore := []
	for r in rows:
		for c in columns:
			var letter: String = _map.terrain[r * columns + c]
			for half in 2:
				var at := Vector2i(c * 2 + r % 2 + half, r)
				if letter in "~-":
					shore.append(at)
					continue
				var color := Color(float(letter == "f"), float(letter == "d"), float(letter == "s"), _map.elevation[r * columns + c] / 99.0)
				known[at] = color
				kinds.set_pixelv(at, color)
				shelf.set_pixelv(at, Color.WHITE)
				spread.append(at)
	for step in 9:  # the land's kinds flow into the sea, so that coasts look like their land
		var next := []
		for at in spread:
			for side in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
				var there: Vector2i = at + side
				if not known.has(there) and there.x >= 0 and there.y >= 0 and there.x < width and there.y < rows:
					known[there] = known[at]
					kinds.set_pixelv(there, known[at])
					shelf.set_pixelv(there, Color.WHITE * (0.8 - step * 0.085))
					next.append(there)
		spread = next
	var done := {}
	for at in shore:
		done[at] = true
	for step in 4:
		var next := []
		for at in shore:
			for side in [Vector2i.LEFT, Vector2i.RIGHT, Vector2i.UP, Vector2i.DOWN]:
				var there: Vector2i = at + side
				if not done.has(there) and there.x >= 0 and there.y >= 0 and there.x < width and there.y < rows:
					done[there] = true
					depth.set_pixelv(there, Color.WHITE * step * 0.25)
					next.append(there)
		shore = next
	for y in rows:
		for x in width:
			if not done.has(Vector2i(x, y)):
				depth.set_pixel(x, y, Color.WHITE)
	cells = ImageTexture.create_from_image(kinds)
	near = ImageTexture.create_from_image(shelf)
	inland = ImageTexture.create_from_image(depth)


func is_land(at: Vector2) -> bool:
	var k := _land.get_width() / size.x
	return _land.get_pixel(clampi(int(at.x * k), 0, _land.get_width() - 1), clampi(int(at.y * k), 0, _land.get_height() - 1)).r > 0.5


## Height, forest, field, and dry (below a half) or cold (above).
func look(at: Vector2) -> Color:
	var k := _ground.get_width() / size.x
	return _ground.get_pixel(clampi(int(at.x * k), 0, _ground.get_width() - 1), clampi(int(at.y * k), 0, _ground.get_height() - 1))


func is_wet(at: Vector2) -> bool:
	return _wet.has(Vector2i(at / 4.0))


## A number between 0 and 1 that belongs to a place.
static func dice(x: int, y: int, use: int) -> float:
	var n := (x * 374761393 + y * 668265263 + use * 974634777) & 0x7fffffff
	n = ((n ^ (n >> 13)) * 1274126177) & 0x7fffffff
	return ((n ^ (n >> 16)) & 0xffff) / 65536.0


## Such numbers flowing into each other, about `wide` map units apart.
static func patches(at: Vector2, wide: float, use: int) -> float:
	var p := at / wide
	var i := Vector2i(p)
	var f := p - Vector2(i)
	f = f * f * (Vector2(3, 3) - 2 * f)
	return lerpf(lerpf(dice(i.x, i.y, use), dice(i.x + 1, i.y, use), f.x), lerpf(dice(i.x, i.y + 1, use), dice(i.x + 1, i.y + 1, use), f.x), f.y)


## Rain runs down to the sea. Where enough of it meets, there is a river. Valleys mostly follow the borders,
## as they often do in nature, which also keeps rivers away from the towns.
func _find_water() -> void:
	var w := int(size.x / STEP) + 1
	var h := int(size.y / STEP) + 1
	var away := PackedInt32Array()  # steps from the nearest border
	away.resize(w * h)
	away.fill(9)
	var edge: Array[int] = []
	for ring in borders:
		for p in ring:
			var i := int(p.y / STEP) * w + int(p.x / STEP)
			if away[i] == 9:
				away[i] = 0
				edge.append(i)
	for step in range(1, 7):
		var next: Array[int] = []
		for i in edge:
			for n in [i - 1, i + 1, i - w, i + w]:
				if n >= 0 and n < w * h and away[n] == 9:
					away[n] = step
					next.append(n)
		edge = next
	var level := PackedInt32Array()
	level.resize(w * h)
	var down := PackedInt32Array()
	down.resize(w * h)
	down.fill(-2)  # not reached yet
	var queue: Array = []
	for n in 600:
		queue.append([] as Array[int])
	for y in h:
		for x in w:
			var i := y * w + x
			var at := Vector2(x + 0.5, y + 0.5) * STEP
			if x == 0 or y == 0 or x == w - 1 or y == h - 1 or not is_land(at):
				down[i] = -1
				queue[0].append(i)
				continue
			level[i] = clampi(int(look(at).r * 430 + away[i] * 13 + dice(x, y, 1) * 14), 1, 599)
	var order: Array[int] = []
	var sides := [-1, 1, -w, w, -w - 1, -w + 1, w - 1, w + 1]
	for q in 600:
		var here: Array[int] = queue[q]
		var k := 0
		while k < here.size():
			var i := here[k]
			k += 1
			if down[i] == -1 and (i < w or i >= w * (h - 1) or i % w == 0 or i % w == w - 1):
				continue
			var turn := i % 8
			for s in 8:
				var n: int = i + sides[(s + turn) % 8]
				if down[n] == -2:
					down[n] = i
					order.append(n)
					queue[maxi(q, level[n])].append(n)
	var flow := PackedFloat32Array()
	flow.resize(w * h)
	var steps := PackedInt32Array()
	steps.resize(w * h)
	for i in order:
		flow[i] = 1.0
		steps[i] = steps[down[i]] + 1 if down[i] >= 0 else 1
	for n in range(order.size() - 1, -1, -1):
		flow[down[order[n]]] += flow[order[n]]
	var fed := {}
	for i in order:
		if flow[i] >= 34:
			fed[down[i]] = true
	var springs := order.filter(func(i): return flow[i] >= 34 and not fed.has(i))
	springs.sort_custom(func(a, b): return steps[a] > steps[b])
	var spot := func(i: int) -> Vector2:
		if down[i] < 0:  # the sea
			return Vector2(i % w + 0.5, i / w + 0.5) * STEP
		return Vector2(i % w + 0.5 + (dice(i, 3, 2) - 0.5) * 0.8, i / w + 0.5 + (dice(i, 5, 2) - 0.5) * 0.8) * STEP
	var used := {}
	for spring in springs:
		var i: int = spring
		while down[i] >= 0 and look(spot.call(i)).r > 0.42 and not used.has(i):
			i = down[i]  # snow and rock feed it, but it shows further down
		var points := PackedVector2Array()
		var widths := PackedFloat32Array()
		while true:
			points.append(spot.call(i))
			widths.append(minf(0.9 + sqrt(flow[i]) * 0.115, 5.2))
			if used.has(i) or down[i] < 0:
				break
			used[i] = true
			i = down[i]
		if points.size() < 4:
			continue
		widths[0] = 0.3
		if down[i] < 0:
			widths[-1] *= 1.7  # the mouth
		if points.size() > 16 and dice(spring, 1, 3) < 0.7:
			var n := int(points.size() * (0.35 + 0.3 * dice(spring, 2, 3)))
			if look(points[n]).r < 0.2 and is_land(points[n]):
				lakes.append({"middle": points[n], "radius": 11.0 + 9.0 * dice(spring, 4, 3)})
		for round in 3:  # rounder each time, with small bends of its own
			var p := PackedVector2Array([points[0]])
			var v := PackedFloat32Array([widths[0]])
			for n in points.size() - 1:
				var way := points[n + 1] - points[n]
				var off := way.orthogonal() * (dice(int(points[n].x * 8), int(points[n].y * 8), 4) - 0.5) * 0.22
				p.append(points[n] + way * 0.25 + off)
				p.append(points[n] + way * 0.75 + off)
				v.append(lerpf(widths[n], widths[n + 1], 0.25))
				v.append(lerpf(widths[n], widths[n + 1], 0.75))
			p.append(points[-1])
			v.append(widths[-1])
			points = p
			widths = v
		rivers.append({"points": points, "widths": widths, "to_sea": down[i] < 0})
		for n in points.size():
			_soak(points[n], widths[n] + 2.5)
	for lake in lakes:
		_soak(lake.middle, lake.radius + 3)


func _soak(middle: Vector2, radius: float) -> void:
	var low := Vector2i((middle - Vector2(radius, radius)) / 4.0)
	var high := Vector2i((middle + Vector2(radius, radius)) / 4.0)
	for y in range(low.y, high.y + 1):
		for x in range(low.x, high.x + 1):
			_wet[Vector2i(x, y)] = true


## Trees, cactuses and large stones, back to front.
func _plant() -> void:
	for y in int(size.y / TREES):
		for x in int(size.x / TREES):
			var at := Vector2(x + 0.15 + 0.7 * dice(x, y, 5), y + 0.5 * dice(x, y, 6)) * TREES
			if not is_land(at):
				continue
			var g := look(at)
			var chance := dice(x, y, 7)
			var dry := clampf(1 - 2 * g.a, 0, 1)
			var cold := clampf(2 * g.a - 1, 0, 1)
			var up := g.r * 100
			var wanted := 0.90 * g.g
			if g.g < 0.5:
				var grove := patches(at, 38, 8)
				wanted = maxf(wanted, 0.16 if grove > 0.68 else 0.022)
				wanted *= 1 - dry * 0.7
				if g.b > 0.4:
					wanted = 0.012
			if up > 44:
				wanted *= 0.15
			var stone := chance > 1 - (0.03 if up > 22 else 0.012 if dry > 0.5 else 0.002)
			if chance > wanted and not stone or is_wet(at):
				continue
			var far := absf(at.y / size.y * 2 - 1)  # from the equator
			var pick := dice(x, y, 9)
			var kind := Sprites.OAK if pick < 0.45 else Sprites.OAK_DARK if pick < 0.8 else Sprites.BIRCH
			if stone:
				kind = Sprites.ROCK_SAND if dry > 0.4 else Sprites.ROCK
			elif cold > 0.4 or up > 40:
				kind = Sprites.FIR_SNOW
			elif dry > 0.45:
				kind = Sprites.CACTUS if pick < 0.45 else Sprites.ACACIA if pick < 0.8 else Sprites.PALM
			elif up > 13 or far + 0.5 * (patches(at, 110, 10) - 0.5) + 0.16 * (pick - 0.5) > 0.6:
				kind = Sprites.FIR if pick < 0.6 else Sprites.FIR_TALL
			elif far < 0.2 and pick > 0.75:
				kind = Sprites.PALM
			var big := (5.8 + 3.0 * dice(x, y, 11)) * (0.75 if stone else 1.0)
			var chunk := Vector2i(at / CHUNK)
			if not chunks.has(chunk):
				chunks[chunk] = PackedFloat32Array()
			chunks[chunk].append_array(plant(at, big, kind, 0.82 + 0.34 * dice(x, y, 12), dice(x, y, 13), 0.0 if stone or kind == Sprites.CACTUS else 0.5))


static func plant(at: Vector2, big: float, kind: int, bright: float, moment: float, bends: float) -> PackedFloat32Array:
	var turned := -big if moment > 0.5 and kind > Sprites.BUSH else big
	return PackedFloat32Array([turned, 0, 0, at.x, 0, big, 0, at.y, kind, bright, moment, bends])


## The small things on the ground of one square, for close views.
func small_plants(square: Vector2i, wide: float) -> PackedFloat32Array:
	var list := PackedFloat32Array()
	var step := 3.1
	var from := Vector2i(Vector2(square) * wide / step)
	for y in range(from.y, from.y + int(wide / step)):
		for x in range(from.x, from.x + int(wide / step)):
			var chance := dice(x, y, 21)
			if chance > 0.62:
				continue
			var at := Vector2(x + dice(x, y, 22), y + dice(x, y, 23)) * step
			if at.x < 0 or at.y < 0 or not is_land(at) or is_wet(at):
				continue
			var g := look(at)
			var up := g.r * 100
			if g.b > 0.4 and chance > 0.02 or up > 48 and chance > 0.05 or g.a > 0.7 and chance > 0.04:
				continue
			var meadow := patches(at, 24, 24)
			var kind := Sprites.TUFT
			var big := 1.5 + 1.3 * dice(x, y, 25)
			if up > 24 or g.a > 0.7:
				kind = Sprites.PEBBLES if chance < 0.2 else Sprites.DRY_TUFT
				if chance > 0.3:
					continue
			elif g.a < 0.32:
				if chance > 0.12:
					continue
				kind = Sprites.DRY_TUFT if chance < 0.08 else Sprites.PEBBLES
			elif chance < 0.018:
				kind = Sprites.BUSH
				big = 3.4
			elif meadow > 0.62 and chance < 0.34:
				kind = Sprites.FLOWERS
			elif chance > 0.42 and g.g > 0.5:
				continue
			list.append_array(plant(at, big, kind, 0.8 + 0.35 * dice(x, y, 26), dice(x, y, 27), 0.0 if kind == Sprites.PEBBLES else 1.0))
	return list
