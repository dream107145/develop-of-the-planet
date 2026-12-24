extends RefCounted
## The natural detail of one planet: heights, coasts, rivers, lakes and plants.
## It is worked out once from the server's map, always with the same result, and has no effect on play.

const Sprites := preload("res://view/sprites.gd")
const WIDE := 4096  # pixels of the height picture
const S := 4.0  # large shapes are described in quarter units
const STEP := 36.0  # map units between the places where water may flow
const TREES := 5.6  # and between the places where a tree may stand
const CHUNK := 400.0
const LEVEL := 22.0  # land above this height rises on the screen, because it is seen from an angle
const TALL := 2.0  # map units up for each step of height; the same numbers are in land.gdshader
const KEPT := 2  # planets in memory; each takes about 100 MB
static var ready := {}  # planet id -> relief
static var atlas: Texture2D
var size: Vector2
var cells: Texture2D  # forest, desert, snow and elevation as the server sent them
var inland: Texture2D
var near: Texture2D
var climate: Texture2D  # swamp, warmth, savanna
var banks: Texture2D  # how close a river or lake is
var volcanoes: Array[Vector4] = []  # place, radius and height, in quarter units
var ground: Texture2D  # heights, forests, fields, dry or cold ground
var coast: Texture2D
var borders: Array[PackedVector2Array] = []  # closed rings with natural bends
var rivers: Array = []  # {points, widths, end}
var lakes: Array = []  # {middle, radius}
var chunks := {}  # Vector2i -> plants, 12 numbers each; worked out when they come into view
var _asked := {}
var _lock := Mutex.new()
var _air: Image
var _near_water: Image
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
		ready[ready.keys()[0]]._finish()
		ready.erase(ready.keys()[0])
	ready[map.planet_id] = made


static func forget() -> void:
	for made in ready.values():
		made._finish()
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
	_find_volcanoes()
	var high := roundi(WIDE * size.y / size.x)
	var sky := ColorRect.new()
	sky.size = Vector2(WIDE / 4, high / 4)
	sky.material = ShaderMaterial.new()
	sky.material.shader = preload("res://shaders/climate.gdshader")
	sky.material.set_shader_parameter("cells", cells)
	sky.material.set_shader_parameter("extent", size)
	var land := Node2D.new()
	land.scale = Vector2.ONE * WIDE / size.x
	for ring in borders:
		var part := Polygon2D.new()
		part.polygon = ring.slice(0, -1)
		land.add_child(part)
	var ports := [_port(host, painter(Vector2(WIDE, high)), Vector2i(WIDE, high), true), _port(host, land, Vector2i(WIDE, high)), _port(host, sky, Vector2i(sky.size))]
	if atlas == null:
		ports.append(_port(host, Sprites.new(), Vector2i(Sprites.TILE * 8, Sprites.TILE * 4)))
	var pictures := await _pictures(ports)
	if pictures[0] == null:  # without a graphics driver, as in headless runs
		return
	_ground = pictures[0]
	_land = pictures[1]
	_air = pictures[2]
	await _apart(host, func():
		_ground.convert(Image.FORMAT_RGBAH)
		_land.convert(Image.FORMAT_L8)
		_find_water()
		_near_water = Image.create(int(size.x / 8) + 1, int(size.y / 8) + 1, false, Image.FORMAT_L8)
		for cell in _wet:
			if cell.x >= 0 and cell.y >= 0 and cell.x < _near_water.get_width() and cell.y < _near_water.get_height():
				_near_water.set_pixelv(cell, Color.WHITE)
		_near_water.resize(_near_water.get_width() / 2, _near_water.get_height() / 2, Image.INTERPOLATE_BILINEAR)
		_near_water.resize(_near_water.get_width() / 4, _near_water.get_height() / 4, Image.INTERPOLATE_TRILINEAR)
		_near_water.resize(_near_water.get_width() * 4, _near_water.get_height() * 4, Image.INTERPOLATE_CUBIC)
		if pictures.size() > 3:
			pictures[3].generate_mipmaps())
	climate = ImageTexture.create_from_image(_air)
	banks = ImageTexture.create_from_image(_near_water)
	# Once more, now with valleys where the water runs
	_ground = (await _pictures([_port(host, painter(Vector2(WIDE, high)), Vector2i(WIDE, high), true)]))[0]
	await _apart(host, func():
		_ground.convert(Image.FORMAT_RGBAH)
		_ground.generate_mipmaps())
	ground = ImageTexture.create_from_image(_ground)
	var blurred: Image = _land.duplicate()
	blurred.resize(2048, high / 2, Image.INTERPOLATE_BILINEAR)
	blurred.resize(1024, high / 4, Image.INTERPOLATE_BILINEAR)
	blurred.resize(4096, high, Image.INTERPOLATE_CUBIC)
	coast = ImageTexture.create_from_image(blurred)
	if pictures.size() > 3:
		atlas = ImageTexture.create_from_image(pictures[3])


## Something that paints the relief of the whole planet, or later of any part of it.
func painter(wide: Vector2) -> ColorRect:
	var paint := ColorRect.new()
	paint.size = wide
	paint.material = ShaderMaterial.new()
	paint.material.shader = preload("res://shaders/height.gdshader")
	for value in [["cells", cells], ["inland", inland], ["extent", size], ["from", Vector2.ZERO], ["span", size], ["volcanoes", eight()]]:
		paint.material.set_shader_parameter(value[0], value[1])
	if banks:
		paint.material.set_shader_parameter("banks", banks)
	return paint


func eight() -> PackedVector4Array:
	var list := PackedVector4Array(volcanoes)
	list.resize(8)
	return list


func _pictures(ports: Array) -> Array:
	await RenderingServer.frame_post_draw
	await RenderingServer.frame_post_draw
	var list := ports.map(func(p): return p.get_texture().get_image())
	for p in ports:
		p.queue_free()
	return list


## Work on another processor core while the window stays alive.
func _apart(host: Node, work: Callable) -> void:
	var task := WorkerThreadPool.add_task(work)
	while not WorkerThreadPool.is_task_completed(task):
		await host.get_tree().process_frame
	WorkerThreadPool.wait_for_task_completion(task)


func _finish() -> void:
	for chunk in _asked:
		WorkerThreadPool.wait_for_task_completion(_asked[chunk])
	_asked.clear()


## Ask for the plants of a square; they appear in `chunks` a moment later.
func ask(chunk: Vector2i) -> void:
	if _asked.has(chunk) or chunks.has(chunk):
		return
	_asked[chunk] = WorkerThreadPool.add_task(func():
		var list := _plant(chunk)
		_lock.lock()
		chunks[chunk] = list
		_lock.unlock())


func answer(chunk: Vector2i) -> bool:
	if _asked.has(chunk):
		if not WorkerThreadPool.is_task_completed(_asked[chunk]):
			return false
		WorkerThreadPool.wait_for_task_completion(_asked[chunk])
		_asked.erase(chunk)
	return chunks.has(chunk)


## Up to six high places, far from each other and from the capitals.
func _find_volcanoes() -> void:
	var found := []
	var columns: int = _map.columns
	for i in _map.terrain.length():
		if _map.terrain[i] == "m":
			found.append(i)
	found.sort_custom(func(a, b): return dice(a, 1, 40) < dice(b, 1, 40))
	for i in found:
		var r := floori(i / float(columns))
		var at := Vector2(26 * (2 * (i % columns) + r % 2 + 1), 15 * (3 * r + 2))
		var free := volcanoes.all(func(v): return at.distance_to(Vector2(v.x, v.y)) > 700)
		var around := [i - 1, i + 1, i - columns, i + columns].all(func(n): return _map.terrain[n] in "mhs")
		if free and around and _map.regions.all(func(c): return at.distance_to(Vector2(c.center[0], c.center[1]) / S) > 125):
			volcanoes.append(Vector4(at.x, at.y, 60 + 22 * dice(i, 2, 40), 74 + 18 * dice(i, 3, 40)))
			if volcanoes.size() == 6:
				return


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
		for round in 4:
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


func lift(at: Vector2) -> float:
	return maxf(0, look(at).r * 100 - LEVEL) * TALL if _ground else 0.0


## Where a place on the ground appears on the map.
func raised(at: Vector2) -> Vector2:
	return at - Vector2(0, lift(at))


## Whether higher ground in front of a place covers it.
func is_hidden(at: Vector2, up: float) -> bool:
	for far in [14.0, 30.0, 50.0, 75.0, 105.0]:
		if lift(at + Vector2(0, far)) > up + far + 2:
			return true
	return false


func is_wet(at: Vector2) -> bool:
	return _wet.has(Vector2i(at / 8.0))


func _read(picture: Image, at: Vector2) -> Color:
	var k := picture.get_width() / size.x
	return picture.get_pixel(clampi(int(at.x * k), 0, picture.get_width() - 1), clampi(int(at.y * k), 0, picture.get_height() - 1))


func air(at: Vector2) -> Color:
	return _read(_air, at)


## The first `count` building places on dry ground, nearest the capital first. New towns get dry ones only.
func fit(places: Array, count: int, only_dry := false) -> Array:
	if _near_water == null:
		return places.slice(0, count)
	var dry := []
	var others := []
	for p in places:
		var at := Vector2(p[0], p[1])
		var good := volcanoes.all(func(v): return at.distance_to(Vector2(v.x, v.y) * S) > v.z * S * 0.2)
		for way in [Vector2.ZERO, Vector2(24, 0), Vector2(-24, 0), Vector2(0, 16), Vector2(0, -22), Vector2(14, 10), Vector2(-14, 10), Vector2(14, -12), Vector2(-14, -12)]:
			good = good and not is_wet(at + way) and is_land(at + way)
		(dry if good else others).append(p)
	return (dry if only_dry else dry + others).slice(0, count)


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
			level[i] = clampi(int(look(at).r * 430 + away[i] * 6 + dice(x, y, 1) * 22), 1, 599)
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
		if flow[i] >= 40:
			fed[down[i]] = true
	var springs := order.filter(func(i): return flow[i] >= 40 and not fed.has(i))
	springs.sort_custom(func(a, b): return steps[a] > steps[b])
	var spot := func(i: int) -> Vector2:
		if down[i] < 0:  # the sea
			return Vector2(i % w + 0.5, i / w + 0.5) * STEP
		return Vector2(i % w + 0.5 + (dice(i, 3, 2) - 0.5) * 0.8, i / w + 0.5 + (dice(i, 5, 2) - 0.5) * 0.8) * STEP
	var used := {}
	for spring in springs:
		var i: int = spring
		while down[i] >= 0 and look(spot.call(i)).r > 0.33 and not used.has(i):
			i = down[i]  # snow and rock feed it, but it shows further down
		var points := PackedVector2Array()
		var widths := PackedFloat32Array()
		while true:
			points.append(spot.call(i))
			widths.append(minf(1.0 + sqrt(flow[i]) * 0.30, 17.0))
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
			if look(points[n]).r < 0.24 and is_land(points[n]):
				lakes.append({"middle": points[n], "radius": 26.0 + 52.0 * pow(dice(spring, 4, 3), 2)})
		for round in 3:  # rounder each time, with small bends of its own
			var p := PackedVector2Array([points[0]])
			var v := PackedFloat32Array([widths[0]])
			for n in points.size() - 1:
				var way := points[n + 1] - points[n]
				var off := way.orthogonal() * (dice(int(points[n].x * 8), int(points[n].y * 8), 4) - 0.5) * 0.34
				p.append(points[n] + way * 0.25 + off)
				p.append(points[n] + way * 0.75 + off)
				v.append(lerpf(widths[n], widths[n + 1], 0.25))
				v.append(lerpf(widths[n], widths[n + 1], 0.75))
			p.append(points[-1])
			v.append(widths[-1])
			points = p
			widths = v
		rivers.append({"points": points, "widths": widths, "to_sea": down[i] < 0})
		for n in range(0, points.size(), 2):
			_soak(points[n], widths[n] + 5)
	for lake in lakes:
		_soak(lake.middle, lake.radius * 1.15 + 5)


func _soak(middle: Vector2, radius: float) -> void:
	var low := Vector2i((middle - Vector2(radius, radius)) / 8.0)
	var high := Vector2i((middle + Vector2(radius, radius)) / 8.0)
	for y in range(low.y, high.y + 1):
		for x in range(low.x, high.x + 1):
			_wet[Vector2i(x, y)] = true


## Trees, cactuses, large stones and the like in one square, back to front. What grows depends on the climate.
func _plant(chunk: Vector2i) -> PackedFloat32Array:
	var list := PackedFloat32Array()
	var low := Vector2i((Vector2(chunk) * CHUNK / TREES).ceil())
	var high := Vector2i((Vector2(chunk + Vector2i.ONE) * CHUNK / TREES).ceil())
	for y in range(low.y, high.y):
		for x in range(low.x, high.x):
			var at := Vector2(x + 1.5 * dice(x, y, 5), y + 1.1 * dice(x, y, 6)) * TREES
			var chance := dice(x, y, 7)
			if chance > 0.93 and chance < 0.965 or not is_land(at):
				continue
			var g := look(at)
			var a := air(at)
			var water := _read(_near_water, at).r
			var dry := clampf(1 - 2 * g.a, 0, 1)
			var cold := clampf(2 * g.a - 1, 0, 1)
			var up := g.r * 100
			var pick := dice(x, y, 9)
			var warm := a.g + 0.16 * (pick - 0.5)
			var wanted := 0.90 * g.g
			if g.g < 0.5:
				var grove := patches(at, 90, 8)
				wanted = maxf(wanted, 0.22 if grove > 0.72 else 0.03)
				if a.r > 0.4:
					wanted = 0.16
				if a.b > 0.5:
					wanted = 0.022
				if dry > 0.45:
					wanted = 0.42 if water > 0.22 else 0.014
				elif water > 0.2:
					wanted = maxf(wanted, 0.2)
				if g.b > 0.4:
					wanted = 0.006
			if up > 44:
				wanted *= 0.15
			var rocky := chance > 1 - (0.035 if up > 22 or cold > 0.5 else 0.02 if dry > 0.5 or warm < 0.25 else 0.003)
			if chance > wanted and not rocky or is_wet(at):
				continue
			var hot := false
			for v in volcanoes:
				hot = hot or at.distance_to(Vector2(v.x, v.y) * S) < v.z * S * 0.8
			if hot and not rocky:
				continue
			var kind := Sprites.OAK if pick < 0.4 else Sprites.OAK_DARK if pick < 0.72 else Sprites.BIRCH if pick < 0.94 else Sprites.AUTUMN
			var tall := 1.0
			if rocky:
				kind = Sprites.RED_ROCK if dry > 0.4 and pick < 0.6 else Sprites.ROCK_SAND if dry > 0.4 else Sprites.ICE if cold > 0.5 and pick < 0.5 else Sprites.BOULDERS if pick < 0.4 else Sprites.ROCK
				tall = 0.6 + 1.3 * pow(dice(x, y, 14), 4)
			elif cold > 0.4 or up > 40:
				kind = Sprites.FIR_SNOW
			elif dry > 0.45:
				if water > 0.22:
					kind = Sprites.PALM if pick < 0.75 else Sprites.BUSH
				else:
					kind = Sprites.CACTUS if pick < 0.4 else Sprites.AGAVE if pick < 0.65 else Sprites.ACACIA if pick < 0.88 else Sprites.DEAD
					tall = 0.55 if kind == Sprites.AGAVE else 1.0
			elif a.r > 0.4 and g.g < 0.5:
				kind = Sprites.WILLOW if pick < 0.35 else Sprites.DEAD if pick < 0.5 else Sprites.REEDS
				tall = 0.6 if kind == Sprites.REEDS else 1.0
			elif up > 13 or warm < 0.40:
				kind = Sprites.FIR if pick < 0.45 else Sprites.FIR_TALL if pick < 0.82 else Sprites.LARCH
				if warm < 0.24 and g.g < 0.5:
					kind = Sprites.HEATHER if pick < 0.7 else Sprites.DEAD
					tall = 0.6
			elif a.b > 0.5 and g.g < 0.5:
				kind = Sprites.ACACIA if pick < 0.72 else Sprites.BUSH if pick < 0.9 else Sprites.DEAD
			elif warm > 0.68:
				kind = Sprites.JUNGLE if pick < 0.42 else Sprites.KAPOK if pick < 0.62 else Sprites.PALM if pick < 0.78 else Sprites.BAMBOO if pick < 0.9 else Sprites.FERN
				tall = 1.25 if kind == Sprites.KAPOK else 0.7 if kind == Sprites.FERN else 1.05
			elif water > 0.25 and pick > 0.6:
				kind = Sprites.WILLOW
			var big := (5.8 + 3.0 * dice(x, y, 11)) * tall
			var rise := lift(at)
			if is_hidden(at, rise):
				continue
			list.append_array(plant(at - Vector2(0, rise), big, kind, 0.82 + 0.34 * dice(x, y, 12), dice(x, y, 13), 0.0 if rocky or kind in [Sprites.CACTUS, Sprites.DEAD] else 0.5))
	return list


static func plant(at: Vector2, big: float, kind: int, bright: float, moment: float, bends: float) -> PackedFloat32Array:
	var turned := -big if moment > 0.5 and kind in Sprites.SMALL else big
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
			var a := air(at)
			var up := g.r * 100
			if g.b > 0.4 and chance > 0.02 or up > 48 and chance > 0.05 or g.a > 0.7 and chance > 0.04:
				continue
			var meadow := patches(at, 24, 24)
			var kind := Sprites.TUFT
			var big := 1.5 + 1.3 * dice(x, y, 25)
			if up > 24 or g.a > 0.7:
				if chance > 0.3:
					continue
				kind = Sprites.PEBBLES if chance < 0.2 else Sprites.DRY_TUFT
			elif g.a < 0.32 and _read(_near_water, at).r < 0.2:
				if chance > 0.12:
					continue
				kind = Sprites.DRY_TUFT if chance < 0.07 else Sprites.AGAVE if chance < 0.08 else Sprites.PEBBLES
			elif chance < 0.014:
				kind = Sprites.BUSH
				big = 3.4
			elif chance < 0.02 and g.g > 0.4:
				kind = Sprites.LOG if meadow > 0.5 else Sprites.MUSHROOMS
				big = 3.6 if kind == Sprites.LOG else 1.6
			elif a.r > 0.4 and chance < 0.3:
				kind = Sprites.REEDS
				big = 2.8
			elif g.g > 0.5 and chance < 0.2 and a.g > 0.35:
				kind = Sprites.FERN
				big = 2.2
			elif a.g < 0.25 and chance < 0.25:
				kind = Sprites.HEATHER
				big = 2.0
			elif a.b > 0.5:
				kind = Sprites.DRY_TUFT
				big *= 1.25
			elif meadow > 0.62 and chance < 0.34:
				kind = Sprites.FLOWERS
			elif chance > 0.42 and g.g > 0.5:
				continue
			var rise := lift(at)
			if up > 12 and is_hidden(at, rise):
				continue
			list.append_array(plant(at - Vector2(0, rise), big, kind, 0.8 + 0.35 * dice(x, y, 26), dice(x, y, 27), 0.0 if kind in [Sprites.PEBBLES, Sprites.LOG, Sprites.MUSHROOMS] else 1.0))
	return list
