extends Node2D
## Country roads from the capital to the other towns and to the deposits. Only for the eye.
## They run in the directions of the streets, go around lakes and high ground, and cross rivers on bridges.

const World := preload("res://view/world.gd")
const Building := preload("res://view/building.gd")
const BRIDGE := preload("res://art/buildings/bridge.png")
const ARCHES := [2, 3, 4, 5, 6, 8]  # rows of that picture, made by scripts/draw_buildings.py
const ARCH := 17.1 / 16  # length of an arch on the plan, for each unit of the road's width
const STEP := 65.0  # half a block of a town, so that roads and streets meet
const WIDE := 10.5  # across, on the plan
const ASPHALT := Color("4b4f54")
const PAINT := Color(0.93, 0.90, 0.80, 0.75)
const WAYS := [Vector2i.RIGHT, Vector2i.DOWN, Vector2i.LEFT, Vector2i.UP]
var relief: RefCounted
var lines: Array[PackedVector2Array] = []  # on the map
var _plan := Transform2D()
var _meshes: Array = []
var _dashes := PackedVector2Array()
var _bridges: Array = []  # [from, to] on the plan
var _costs := {}
var _inside := {}


func _init() -> void:
	show_behind_parent = true
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS


static func plan_of(center: Vector2) -> Transform2D:
	return Transform2D(Vector2(0.5, 0.5 * Building.FLAT), Vector2(-0.5, 0.5 * Building.FLAT), center)


func _node(at: Vector2) -> Vector2i:
	return Vector2i(((_plan.affine_inverse() * at) / STEP).round()) + Vector2i.ONE


func _place(node: Vector2i) -> Vector2:
	return Vector2(node - Vector2i.ONE) * STEP


## Towns are lists of street corners on the map, the capital's first. `ground` holds the middles of plots in use.
func find(plan: Transform2D, towns: Array, signs: Array, ground: Array) -> void:
	_plan = plan
	lines = []
	_meshes = []
	_dashes = PackedVector2Array()
	_bridges = []
	_costs = {}
	_inside = {}
	queue_redraw()
	if relief == null or relief.coast == null or towns.is_empty() or towns[0].is_empty():
		return
	for at in ground:
		_inside[_node(at)] = true
	var goals := {}  # node -> number of the goal
	for t in range(1, towns.size()):
		for at in towns[t]:
			goals[_node(at)] = t
	for s in signs.size():
		goals[_node(signs[s])] = towns.size() + s
	var starts: Array = towns[0].map(_node)
	var low: Vector2i = starts[0]
	var high := low
	for n in starts + goals.keys():
		low = low.min(n)
		high = high.max(n)
	low -= Vector2i(5, 5)
	var size: Vector2i = high + Vector2i(6, 6) - low
	var before := PackedInt32Array()  # state -> the state it was reached from; a state is a node and a direction
	before.resize(size.x * size.y * 4)
	before.fill(-2)
	var queue := {0: []}
	var waiting := 0
	for n in starts:
		for d in 4:
			queue[0].append([((n.y - low.y) * size.x + n.x - low.x) * 4 + d, -1])
			waiting += 1
	var found := {}
	var ends: Array = []
	var cost := -1
	var wanted := towns.size() - 1 + signs.size()
	while waiting > 0 and found.size() < wanted:
		cost += 1
		if not queue.has(cost):
			continue
		var here: Array = queue[cost]
		var k := 0
		while k < here.size():
			var state: int = here[k][0]
			var from: int = here[k][1]
			k += 1
			waiting -= 1
			if before[state] != -2:
				continue
			before[state] = from
			var cell := state >> 2
			var node := low + Vector2i(cell % size.x, floori(cell / float(size.x)))
			if goals.has(node) and not found.has(goals[node]):
				found[goals[node]] = true
				ends.append(state)
			for d in 4:
				if d == (state + 2) % 4:
					continue
				var next: Vector2i = node + WAYS[d]
				if next.x < low.x or next.y < low.y or next.x >= low.x + size.x or next.y >= low.y + size.y:
					continue
				var steps := _cost(node, next)
				if steps < 0:
					continue
				if d != state % 4 and from != -1:
					steps += 14
				var to := cost + steps
				if not queue.has(to):
					queue[to] = []
				queue[to].append([((next.y - low.y) * size.x + next.x - low.x) * 4 + d, state])
				waiting += 1
		queue.erase(cost)
	var used := {}
	for end in ends:
		var nodes: Array[Vector2i] = []
		var state: int = end
		while state >= 0:
			var cell := state >> 2
			var node := low + Vector2i(cell % size.x, floori(cell / float(size.x)))
			if nodes.is_empty() or nodes[-1] != node:
				nodes.append(node)
			if used.has(node):  # from here on, it is a road already
				break
			used[node] = true
			state = before[state]
		if nodes.size() > 1:
			_lay(nodes)


func _cost(a: Vector2i, b: Vector2i) -> int:
	var key := [a, b] if a < b else [b, a]
	if not _costs.has(key):
		var cost := 10.0
		if _inside.has(a) or _inside.has(b):
			cost += 120
		for t in [0.25, 0.5, 0.75, 1.0]:
			var at: Vector2 = _plan * _place(key[0]).lerp(_place(key[1]), t)
			if not relief.is_land(at):
				cost = INF
				break
			cost += pow(relief.look(at).r * 100 / 15, 2) * 2 + (22.0 if relief.is_wet(at) else 0.0)
		_costs[key] = -1 if cost == INF else mini(int(cost), 900)
	return _costs[key]


## From the nodes of one road to its line with round bends, its surface and its bridges.
func _lay(nodes: Array[Vector2i]) -> void:
	var corners := PackedVector2Array([_place(nodes[0])])
	for n in range(1, nodes.size() - 1):
		if nodes[n + 1] - nodes[n] != nodes[n] - nodes[n - 1]:
			corners.append(_place(nodes[n]))
	corners.append(_place(nodes[-1]))
	var gone := 0.0  # a road never ends in the water
	for far in range(0, int(corners[0].distance_to(corners[1])) - 10, 6):
		if relief.is_wet(_plan * corners[0].move_toward(corners[1], far)) and far - gone < 30:
			gone = far + 18
	corners[0] = corners[0].move_toward(corners[1], gone)
	var line := PackedVector2Array([corners[0]])
	for n in range(1, corners.size()):
		var way := (corners[n] - corners[n - 1]).normalized()
		var end := corners[n]
		if n < corners.size() - 1:
			end -= way * 26
		var from := line[-1]
		var parts := maxi(1, ceili(from.distance_to(end) / 13))
		for k in range(1, parts + 1):
			line.append(from.lerp(end, k / float(parts)))
		_span(from, end)
		if n < corners.size() - 1:
			var to := corners[n] + (corners[n + 1] - corners[n]).normalized() * 26
			for k in range(1, 5):
				line.append(end.bezier_interpolate(end.lerp(corners[n], 0.6), to.lerp(corners[n], 0.6), to, k / 5.0))
			line.append(to)
	var on_map := PackedVector2Array()
	for p in line:
		on_map.append(relief.raised(_plan * p))
	lines.append(on_map)
	for look in [[WIDE + 4.5, Color(0.25, 0.23, 0.17, 0.55)], [WIDE, ASPHALT]]:
		var sides := PackedVector2Array()
		for n in line.size():
			var aside: Vector2 = (line[mini(n + 1, line.size() - 1)] - line[maxi(n - 1, 0)]).normalized().orthogonal() * look[0] / 2
			for side in [-1, 1]:
				sides.append(on_map[n] + _plan.basis_xform(aside * side))
		var nothing := PackedVector2Array()  # there is no texture
		nothing.resize(sides.size())
		_meshes.append([World._mesh(Mesh.PRIMITIVE_TRIANGLE_STRIP, sides, nothing), look[1]])
	for n in range(1, line.size() - 1, 1):
		_dashes.append_array([on_map[n], on_map[n].lerp(on_map[n + 1], 0.45)])


## Bridges over the water on a straight part.
func _span(from: Vector2, to: Vector2) -> void:
	var long := from.distance_to(to)
	var first := -1.0
	var last := -1.0
	for gone in range(0, int(long) + 1, 6):
		if relief.is_wet(_plan * from.move_toward(to, gone)):
			if first < 0:
				first = gone
			last = gone
		elif first >= 0 and gone - last > 40:
			_bridges.append([from.move_toward(to, maxf(0, first - 5)), from.move_toward(to, minf(long, last + 5))])
			first = -1.0
	if first >= 0:
		_bridges.append([from.move_toward(to, maxf(0, first - 5)), from.move_toward(to, minf(long, last + 5))])


func _draw() -> void:
	for layer in 2:  # all shoulders first, so that they never lie on another road
		for n in range(layer, _meshes.size(), 2):
			draw_mesh(_meshes[n][0], null, Transform2D(), _meshes[n][1])
	if _dashes:
		draw_multiline(_dashes, PAINT, 0.5)
	for b in _bridges:
		paint_bridge(self, relief.raised(_plan * b[0]), relief.raised(_plan * b[1]), WIDE)


## How many arches a bridge needs to be at least this long.
static func arches(long: float, wide: float) -> int:
	for n in ARCHES:
		if n * ARCH * wide >= long:
			return n
	return ARCHES[-1]


## The picture has a row for each length, first for roads to the lower right, then to the upper right. The road itself
## is left open. A bridge is never stretched: it reaches a little further than asked, and very long ones are repeated.
## `wide` is the width of the road on the plan.
static func paint_bridge(on: CanvasItem, from: Vector2, to: Vector2, wide: float) -> void:
	if from.x > to.x:
		var other := from
		from = to
		to = other
	var long := (to.x - from.x) * 2  # on the plan
	var pieces := maxi(1, ceili(long / (ARCHES[-1] * ARCH * wide) - 0.05))
	var count := arches(long / pieces - 0.5, wide)
	var top := 0
	for n in ARCHES:
		if n == count:
			break
		top += _size(n).y
	var size := _size(count)
	var part := Rect2(Vector2(size.x if to.y < from.y else 0, top), size)
	var share := 5.7 * sqrt(0.5) / 30 * wide / 16  # map units for a pixel
	for n in pieces:
		var middle := from.lerp(to, (n + 0.5) / pieces)
		on.draw_texture_rect_region(BRIDGE, Rect2(middle - Vector2(size) * share / 2, Vector2(size) * share), part)


static func _size(count: int) -> Vector2i:
	return Vector2i(64 * count + 102, 36 * count + 150)
