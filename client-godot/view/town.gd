extends Node2D
## What lies between the buildings: streets with cars, pavements, parks, the town square and roads to the deposits.
## Only for the eye. It follows the town plan of server/app/domain/layout.py.

const Building := preload("res://view/building.gd")
const Relief := preload("res://view/relief.gd")
const Sprites := preload("res://view/sprites.gd")
const PLOT := 57.0  # along one plot, as on the server
const STREET := 16.0
const BLOCK := 2 * PLOT + STREET
const CELL := 32.0  # the step in which country roads look for their way
const ASPHALT := Color("4b4f54")
const PAVED := Color("a9a69c")
const LAWN := Color("5f7f3a")
const PAINT := Color(0.93, 0.90, 0.80, 0.75)
const CARS := [Color("d9dde0"), Color("b8402f"), Color("2f5f9a"), Color("26292d"), Color("d8a531"), Color("6f8f86")]
var relief: Relief
var center := Vector2.INF
var signs: Array = []  # where the deposits are
var still := false
var things: Array = []  # {at, kind, big}: trees and lamps, which buildings may hide
var ground: Array[Vector2] = []  # middles of all plots that are streets, buildings or parks now
var roads: Array[PackedVector2Array] = []
var _plan := Transform2D()  # from the plan, where streets are straight, to the map
var _cells := {}  # Vector2i -> plot number
var _used := {}
var _blocks := {}
var _streets := {}  # Vector3i(corner, direction)
var _ways := {}  # corner -> corners next to it
var _cars: Array = []
var _traffic := Node2D.new()


func _init() -> void:
	show_behind_parent = true
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(_traffic)
	_traffic.draw.connect(_draw_cars)


## Returns whether the town has changed.
func show_town(places: Array, used: Array) -> bool:
	if center == Vector2.INF:
		return false
	_plan = Transform2D(Vector2(0.5, 0.5 * Building.FLAT), Vector2(-0.5, 0.5 * Building.FLAT), center)
	var cells := {}
	for n in places.size():
		var at := _plan.affine_inverse() * Vector2(places[n][0], places[n][1])
		var block := (at / BLOCK).round()
		cells[Vector2i(block) * 2 + Vector2i(int(at.x > block.x * BLOCK), int(at.y > block.y * BLOCK))] = n
	var taken := {}
	for n in used:
		taken[n] = true
	if cells.hash() == _cells.hash() and taken.hash() == _used.hash():
		return false
	_cells = cells
	_used = taken
	_blocks = {Vector2i.ZERO: true}
	for cell in cells:
		if taken.has(cells[cell]):
			_blocks[Vector2i(floori(cell.x / 2.0), floori(cell.y / 2.0))] = true
	_lay_streets()
	_place_things()
	_find_roads()
	_start_cars()
	queue_redraw()
	return true


## The part of the map that the town covers.
func bounds() -> Rect2:
	var all := Rect2(center, Vector2.ZERO)
	for at in ground:
		all = all.expand(at)
	return all.grow(45)


func _corner(c: Vector2i) -> Vector2:
	return (Vector2(c) - Vector2(0.5, 0.5)) * BLOCK


func _middle(cell: Vector2i) -> Vector2:
	var block := Vector2(floorf(cell.x / 2.0), floorf(cell.y / 2.0))
	return block * BLOCK + (Vector2(posmod(cell.x, 2), posmod(cell.y, 2)) - Vector2(0.5, 0.5)) * PLOT


func _dry(corner: Vector2i) -> bool:
	var at := _plan * _corner(corner)
	if relief == null or relief.coast == null:
		return true
	for lake in relief.lakes:  # rivers are narrow enough for a bridge
		if ((at - lake.middle) / Vector2(1.25, 0.8)).length() < lake.radius * 1.25:
			return false
	return relief.is_land(at)


func _wet(at: Vector2) -> bool:
	return relief != null and relief.coast != null and relief.is_wet(_plan * at)


func _lay_streets() -> void:
	_streets = {}
	_ways = {}
	for b in _blocks:
		for s in [Vector3i(b.x, b.y, 0), Vector3i(b.x, b.y + 1, 0), Vector3i(b.x, b.y, 1), Vector3i(b.x + 1, b.y, 1)]:
			var from := Vector2i(s.x, s.y)
			var to := from + (Vector2i.DOWN if s.z else Vector2i.RIGHT)
			if _streets.has(s) or not (_dry(from) and _dry(to)):
				continue
			_streets[s] = true
			for pair in [[from, to], [to, from]]:
				if not _ways.has(pair[0]):
					_ways[pair[0]] = []
				_ways[pair[0]].append(pair[1])


## What a plot without a building is used for: a park, a car park or a meadow.
func _use(cell: Vector2i) -> int:
	var luck := Relief.dice(cell.x + 500, cell.y + 500, 31)
	return 0 if luck < 0.55 else 1 if luck < 0.75 else 2


func _place_things() -> void:
	things = []
	ground = []
	var tree := Sprites.OAK
	if relief and relief.coast:
		var here := relief.look(center)
		var warm := relief.air(center).g
		tree = Sprites.PALM if here.a < 0.28 or warm > 0.68 else Sprites.FIR if here.a > 0.7 or warm < 0.4 else Sprites.OAK
	for b in _blocks:
		var middle: Vector2 = Vector2(b) * BLOCK
		for side in [[Vector2(0, -1), Vector3i(b.x, b.y, 0)], [Vector2(1, 0), Vector3i(b.x + 1, b.y, 1)], [Vector2(0, 1), Vector3i(b.x, b.y + 1, 0)], [Vector2(-1, 0), Vector3i(b.x, b.y, 1)]]:
			var way: Vector2 = side[0]
			if _streets.has(side[1]) and not _wet(middle + way * PLOT):
				_add(middle + way * (PLOT + 0.5), "tree", 9.0, tree)
				_add(middle + (way + way.orthogonal()) * (PLOT + 0.5), "lamp", 8.0)
		for x in 2:
			for y in 2:
				var cell: Vector2i = b * 2 + Vector2i(x, y)
				if b != Vector2i.ZERO and not _cells.has(cell):
					continue
				ground.append(_plan * _middle(cell))
				if b != Vector2i.ZERO and not _used.has(_cells[cell]) and _use(cell) != 1:
					for n in 6 if _use(cell) == 0 else 2:
						var off := Vector2(Relief.dice(cell.x + 500, cell.y + 500, 40 + n) - 0.5, Relief.dice(cell.x + 500, cell.y + 500, 50 + n) - 0.5) * (PLOT - 14)
						_add(_middle(cell) + off, "tree", 9.0 + 5.0 * Relief.dice(cell.x + 500, cell.y + 500, 60 + n), tree if n % 3 else Sprites.BUSH)
	for x in [-1, 1]:
		for y in [-1, 1]:
			for spot in [Vector2(40, 40), Vector2(40, 24), Vector2(24, 40)]:
				_add(spot * Vector2(x, y), "tree", 12.0, tree)
			_add(Vector2(17 * x, 17 * y), "lamp", 8.0)
	_add(Vector2.ZERO, "column", 20.0)


func _add(at: Vector2, kind: String, big: float, picture := 0) -> void:
	things.append({"at": _plan * at, "kind": kind, "big": big, "picture": picture})


## Country roads from the edge of the town to the deposits, around lakes and high ground, over rivers by bridge.
func _find_roads() -> void:
	roads = []
	if relief == null or relief.coast == null or _ways.is_empty():
		return
	var area := Rect2(center, Vector2.ZERO)
	for s in signs:
		area = area.expand(s)
	area = area.grow(320)
	var grid := AStarGrid2D.new()
	grid.region = Rect2i(Vector2i(area.position / CELL), Vector2i(area.size / CELL))
	grid.cell_size = Vector2(CELL, CELL)
	grid.default_compute_heuristic = AStarGrid2D.HEURISTIC_EUCLIDEAN
	grid.default_estimate_heuristic = AStarGrid2D.HEURISTIC_EUCLIDEAN
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ALWAYS
	grid.update()
	var town := {}
	for at in ground:
		town[Vector2i(at / CELL)] = true
	for y in range(grid.region.position.y, grid.region.end.y):
		for x in range(grid.region.position.x, grid.region.end.x):
			var cell := Vector2i(x, y)
			var at := (Vector2(cell) + Vector2(0.5, 0.5)) * CELL
			if not relief.is_land(at):
				grid.set_point_solid(cell)
				continue
			var cost := 1.0 + pow(relief.look(at).r * 100 / 14, 2) + 0.8 * Relief.dice(x, y, 33)
			grid.set_point_weight_scale(cell, cost + (9.0 if relief.is_wet(at) else 0.0) + (6.0 if town.has(cell) else 0.0))
	for s in signs:
		var from := Vector2.INF
		for c in _ways:
			var at := _plan * _corner(c)
			if at.distance_to(s) < from.distance_to(s):
				from = at
		var start := Vector2i(from / CELL)
		var goal := Vector2i(s / CELL)
		if not grid.is_in_boundsv(start) or not grid.is_in_boundsv(goal):
			continue
		grid.set_point_solid(start, false)
		var way := grid.get_id_path(start, goal)
		if way.size() < 3:
			continue
		var line := PackedVector2Array([from])
		for n in range(2, way.size() - 1, 2):
			line.append((Vector2(way[n]) + Vector2(0.5, 0.5)) * CELL)
			grid.set_point_weight_scale(way[n], 0.6)  # later roads may join this one
			grid.set_point_weight_scale(way[n - 1], 0.6)
		line.append(s)
		for turn in 3:
			var soft := PackedVector2Array([line[0]])
			for n in line.size() - 1:
				soft.append(line[n].lerp(line[n + 1], 0.25))
				soft.append(line[n].lerp(line[n + 1], 0.75))
			soft.append(line[-1])
			line = soft
		roads.append(line)


func _draw() -> void:
	if _blocks.is_empty():
		return
	for color in [Color(0.25, 0.23, 0.17, 0.55), ASPHALT]:
		for line in roads:
			draw_polyline(line, color, 9.0 if color != ASPHALT else 6.6, true)
	for line in roads:
		for n in line.size() - 1:
			if relief.is_wet(line[n]) or relief.is_wet(line[n + 1]):
				var side := (line[n + 1] - line[n]).normalized().orthogonal() * 4.2
				draw_line(line[n], line[n + 1], ASPHALT.lightened(0.18), 8.4)
				draw_line(line[n] + side, line[n + 1] + side, PAVED.lightened(0.3), 1.2, true)
				draw_line(line[n] - side, line[n + 1] - side, PAVED.lightened(0.3), 1.2, true)
		_dashes(line)
	draw_set_transform_matrix(_plan)
	for c in _ways:
		draw_rect(Rect2(_corner(c) - Vector2(STREET, STREET) / 2, Vector2(STREET, STREET)), ASPHALT)
	for s in _streets:
		_draw_street(s)
	for b in _blocks:
		for x in 2:
			for y in 2:
				var cell: Vector2i = b * 2 + Vector2i(x, y)
				if b == Vector2i.ZERO or _cells.has(cell):
					_draw_plot(cell, b == Vector2i.ZERO)
	_draw_square()
	draw_set_transform_matrix(Transform2D())


func _dashes(line: PackedVector2Array) -> void:
	var marks := PackedVector2Array()
	var gone := 0.0
	for n in line.size() - 1:
		gone += line[n].distance_to(line[n + 1])
		if gone > 9:
			gone = 0.0
			marks.append_array([line[n], line[n].move_toward(line[n + 1], 4)])
	if marks:
		draw_multiline(marks, PAINT, 0.6)


func _draw_street(s: Vector3i) -> void:
	var from := _corner(Vector2i(s.x, s.y))
	var along := Vector2.DOWN if s.z else Vector2.RIGHT
	var over := Vector2(along.y, along.x)
	draw_rect(Rect2(from + along * STREET / 2 - over * STREET / 2, along * (BLOCK - STREET) + over * STREET), ASPHALT)
	if _wet(from + along * BLOCK / 2) or _wet(from + along * 30) or _wet(from + along * (BLOCK - 30)):  # the rails of a bridge
		for side in [-1, 1]:
			draw_line(from + along * 10 + over * side * 7.4, from + along * (BLOCK - 10) + over * side * 7.4, PAVED.lightened(0.3), 1.6)
	var marks := PackedVector2Array()
	for n in range(15, int(BLOCK) - 18, 9):
		marks.append_array([from + along * n, from + along * (n + 4.5)])
	draw_multiline(marks, PAINT, 0.7)
	for end in [STREET / 2 + 1.5, BLOCK - STREET / 2 - 4.5]:  # zebra crossings
		for n in 5:
			draw_rect(Rect2(from + along * end + over * (n * 2.5 - 5.7), along * 3 + over * 1.4), PAINT)


func _draw_plot(cell: Vector2i, square: bool) -> void:
	var middle := _middle(cell)
	var side := Vector2(PLOT, PLOT)
	var out := Vector2(1 if posmod(cell.x, 2) else -1, 1 if posmod(cell.y, 2) else -1) * 1.5  # the kerb
	draw_rect(Rect2(middle - side / 2, side).merge(Rect2(middle - side / 2 + out, side)), PAVED)
	if square or _used.has(_cells[cell]):
		return
	var inner := Rect2(middle - side / 2, side).grow(-2.5)
	match _use(cell):
		0:
			draw_rect(inner, LAWN)
			draw_line(inner.position, inner.end, Color("c9b88e"), 3.0)
			draw_line(Vector2(inner.end.x, inner.position.y), Vector2(inner.position.x, inner.end.y), Color("c9b88e"), 3.0)
			draw_circle(middle, 8, Color("c9b88e"))
			draw_circle(middle, 5, Color("4d93ad"))
		1:
			draw_rect(inner, ASPHALT.lightened(0.10))
			for n in 8:
				for row in 2:
					var at := inner.position + Vector2(4 + n * 5.6, 8 + row * 24)
					draw_line(at, at + Vector2(0, 11), PAINT, 0.5)
					var luck := Relief.dice(cell.x * 8 + n + 900, cell.y + 500, 70 + row)
					if n < 7 and luck < 0.6:
						draw_rect(Rect2(at + Vector2(1.2, 2), Vector2(3.2, 6.8)), CARS[int(luck * 10)])
						draw_rect(Rect2(at + Vector2(1.6, 4), Vector2(2.4, 2.8)), CARS[int(luck * 10)].lightened(0.35))
		2:
			draw_rect(inner, LAWN.lerp(Color("8f8a4a"), 0.35))


## The town square around the capital's fountain.
func _draw_square() -> void:
	var stone := Color("c4bca8")
	draw_rect(Rect2(-55, -55, 110, 110), stone)
	for x in [-1, 1]:
		for y in [-1, 1]:
			var lawn := Rect2(Vector2(12 * x, 12 * y), Vector2(38 * x, 38 * y)).abs()
			draw_rect(lawn, LAWN)
			draw_rect(lawn, stone.darkened(0.25), false, 1.0)
	draw_circle(Vector2.ZERO, 24, stone.darkened(0.12))
	draw_circle(Vector2.ZERO, 19, stone.lightened(0.25))
	draw_circle(Vector2.ZERO, 16.5, Color("3f8fb0"))
	draw_circle(Vector2(-2, -2), 10, Color("6db7d1"))
	draw_circle(Vector2.ZERO, 5, stone.lightened(0.25))


## Trees, lamps and the column on the square, drawn among the buildings.
static func paint(on: CanvasItem, thing: Dictionary) -> void:
	var at: Vector2 = thing.at
	var big: float = thing.big
	match thing.kind:
		"tree":
			if Relief.atlas:
				var tile := Vector2(thing.picture % 8, floori(thing.picture / 8.0)) * Sprites.TILE
				on.draw_texture_rect_region(Relief.atlas, Rect2(at - Vector2(big * 0.5, big * 0.88), Vector2(big, big)), Rect2(tile, Vector2(Sprites.TILE, Sprites.TILE)))
		"lamp":
			on.draw_line(at, at - Vector2(0, big), Color("2b3036"), 0.6, true)
			on.draw_line(at - Vector2(0, big), at + Vector2(2.2, -big), Color("2b3036"), 0.5, true)
			on.draw_circle(at + Vector2(2.2, -big + 0.3), 0.7, Color("ffe9a8"), true, -1, true)
		"column":
			on.draw_rect(Rect2(at.x - 1.6, at.y - big, 3.2, big), Color("ddd6c4"))
			on.draw_rect(Rect2(at.x + 0.4, at.y - big, 1.2, big), Color("aaa28e"))
			on.draw_rect(Rect2(at.x - 2.4, at.y - big - 1, 4.8, 1.4), Color("eee8d8"))
			on.draw_circle(at - Vector2(0, big + 3), 2.2, Color("e8bd62"), true, -1, true)


func _start_cars() -> void:
	var dice := RandomNumberGenerator.new()
	dice.seed = 5
	_cars = _cars.filter(func(c): return _ways.has(c.from) and c.to in _ways[c.from])
	var corners := _ways.keys()
	while corners and _cars.size() < mini(90, _streets.size()):
		var from: Vector2i = corners[dice.randi() % corners.size()]
		_cars.append({"from": from, "to": _ways[from][dice.randi() % _ways[from].size()], "gone": dice.randf() * BLOCK, "fast": dice.randf_range(13, 21),
			"color": CARS[dice.randi() % CARS.size()], "long": 11.0 if dice.randf() < 0.2 else 7.0})
	_traffic.queue_redraw()


func _process(delta: float) -> void:
	if still or _cars.is_empty() or get_global_transform().x.length() < 0.9:
		return
	for c in _cars:
		c.gone += c.fast * delta
		if c.gone > BLOCK:
			c.gone -= BLOCK
			var next: Array = _ways[c.to].filter(func(n): return n != c.from)
			var before: Vector2i = c.from
			c.from = c.to
			c.to = next.pick_random() if next else before
	_traffic.queue_redraw()


func _draw_cars() -> void:
	for c in _cars:
		var way := Vector2(c.to - c.from)
		var at: Vector2 = _corner(c.from) + way * c.gone + way.orthogonal() * -3.6  # on the right
		var half: Vector2 = (way.abs() * c.long + way.abs().orthogonal().abs() * 3.6) / 2
		_traffic.draw_set_transform_matrix(_plan)
		_traffic.draw_rect(Rect2(at - half + Vector2(0.8, 0.8), half * 2), Color(0, 0, 0, 0.35))
		_traffic.draw_rect(Rect2(at - half, half * 2), c.color.darkened(0.3))
		_traffic.draw_set_transform_matrix(_plan.translated(Vector2(0, -1.3)))
		_traffic.draw_rect(Rect2(at - half, half * 2), c.color)
		_traffic.draw_rect(Rect2(at - half * 0.6, half * 1.2), Color("2a3b48"))
	_traffic.draw_set_transform_matrix(Transform2D())
