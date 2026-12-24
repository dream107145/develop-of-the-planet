extends Node2D
## What lies between the buildings of one town: streets with cars, pavements, parks and the town square.
## Only for the eye. It follows the town plan of server/app/domain/layout.py.

const Building := preload("res://view/building.gd")
const Relief := preload("res://view/relief.gd")
const Sprites := preload("res://view/sprites.gd")
const Roads := preload("res://view/roads.gd")
const PLOT := 57.0  # along one plot, as on the server
const STREET := 16.0
const BLOCK := 2 * PLOT + STREET
const SQUARE := 68.0  # the paved middle of the square; gardens lie around it
const ASPHALT := Color("4b4f54")
const PAVED := Color("a9a69c")
const LAWN := Color("5f7f3a")
const PAINT := Color(0.93, 0.90, 0.80, 0.75)
const VEHICLES := preload("res://art/vehicles.png")  # made by scripts/draw_vehicles.py: a row for each, 16 directions
const LONG := [6.4, 6.4, 6.4, 6.4, 6.4, 6.4, 6.4, 6.4, 8.1, 9.7, 12.9, 12.9]  # the length of each vehicle, as the parked cars
const CAR := 10.6  # map units along one picture of a vehicle
const LANE := 3.6  # from the middle of the street
const BEND := 10.0  # a turn starts and ends this far from the middle of a crossing
var relief: Relief
var center := Vector2.INF
var still := false
var things: Array = []  # {at, kind, big}: trees, lamps and parks, which buildings may hide
var ground: Array[Vector2] = []  # middles of all plots that are streets, buildings or parks now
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
func show_town(places: Dictionary, used: Array) -> bool:
	if center == Vector2.INF:
		return false
	_plan = Roads.plan_of(center)
	var cells := {}
	for n in places:
		var at: Vector2 = _plan.affine_inverse() * places[n]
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
	_start_cars()
	queue_redraw()
	return true


## The part of the map that the town covers.
func bounds() -> Rect2:
	var all := Rect2(center, Vector2.ZERO)
	for at in ground:
		all = all.expand(at)
	return all.grow(45)


## The corners of its streets on the map.
func corners() -> Array:
	return _ways.keys().map(func(c): return _plan * _corner(c))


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
		if ((at - lake.middle) / Vector2(1.25, 0.7)).length() < lake.radius * 1.25:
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
	return 0 if luck < 0.5 else 1 if luck < 0.7 else 2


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
				_add(middle + (way + way.orthogonal()) * (PLOT + 0.5), "lamp", 6.2)
		for x in 2:
			for y in 2:
				var cell: Vector2i = b * 2 + Vector2i(x, y)
				if b != Vector2i.ZERO and not _cells.has(cell):
					continue
				ground.append(_plan * _middle(cell))
				if b == Vector2i.ZERO or _used.has(_cells[cell]):
					continue
				if _use(cell) < 2:
					_add(_middle(cell), ["park", "car_park"][_use(cell)], PLOT - 4)
				else:
					for n in 4:
						var off := Vector2(Relief.dice(cell.x + 500, cell.y + 500, 40 + n) - 0.5, Relief.dice(cell.x + 500, cell.y + 500, 50 + n) - 0.5) * (PLOT - 14)
						_add(_middle(cell) + off, "tree", 9.0 + 5.0 * Relief.dice(cell.x + 500, cell.y + 500, 60 + n), tree if n % 3 else Sprites.BUSH)
	_add(Vector2.ZERO, "square", SQUARE)
	for n in 16:  # trees and bushes in the gardens
		var side := Vector2([-1, 1, 1, -1][n % 4], [-1, -1, 1, 1][n % 4])
		var at: Vector2 = [Vector2(47, 47), Vector2(47, 26), Vector2(26, 47), Vector2(43, 14)][floori(n / 4.0)]
		_add(at * side, "tree", 8.5 if n < 12 else 4.0, tree if n < 12 else Sprites.BUSH)


func _add(at: Vector2, kind: String, big: float, picture := 0) -> void:
	things.append({"at": _plan * at, "kind": kind, "big": big, "picture": picture})


func _draw() -> void:
	if _blocks.is_empty():
		return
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
	draw_set_transform_matrix(Transform2D())
	for s in _streets:
		var from := _corner(Vector2i(s.x, s.y))
		var along := Vector2.DOWN if s.z else Vector2.RIGHT
		var wet := _crossing(from, along)
		if wet:
			Roads.paint_bridge(self, _plan * (from + along * wet[0]), _plan * (from + along * wet[1]), STREET)


## From where to where a street needs a bridge, or nothing.
func _crossing(from: Vector2, along: Vector2) -> Array:
	var wet := range(16, int(BLOCK) - 14, 5).filter(func(n): return _wet(from + along * n))
	if wet.size() < 3:
		return []
	var long: float = Roads.ARCH * STREET * Roads.arches(wet[-1] - wet[0] + 12, STREET)
	var start := clampf((wet[0] + wet[-1] - long) / 2.0, STREET / 2 + 5.5, BLOCK - STREET / 2 - 5.5 - long)
	return [start, start + long]


func _draw_street(s: Vector3i) -> void:
	var from := _corner(Vector2i(s.x, s.y))
	var along := Vector2.DOWN if s.z else Vector2.RIGHT
	var over := Vector2(along.y, along.x)
	draw_rect(Rect2(from + along * STREET / 2 - over * STREET / 2, along * (BLOCK - STREET) + over * STREET), ASPHALT)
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
	if square:  # gardens with paths from the streets to the middle
		draw_rect(Rect2(middle - side / 2, side).grow(-4), LAWN.darkened(0.22))
		draw_rect(Rect2(middle - side / 2, side).grow(-5), LAWN)
		for way: Vector2 in [Vector2.RIGHT, Vector2.DOWN]:
			var inward := -Vector2(signf(middle.x), signf(middle.y)) * way.orthogonal().abs()
			draw_rect(Rect2(middle - side / 2 * way + inward * (PLOT / 2) - inward.abs() * 6, side * way + inward.abs() * 12), PAVED.lightened(0.08))
		return
	if _used.has(_cells[cell]):
		return
	var inner := Rect2(middle - side / 2, side).grow(-2.5)
	if _use(cell) == 2:
		draw_rect(inner, LAWN.lerp(Color("8f8a4a"), 0.35))


## Trees, lamps, parks and the town square, drawn among the buildings.
static func paint(on: CanvasItem, thing: Dictionary) -> void:
	var at: Vector2 = thing.at
	var big: float = thing.big
	match thing.kind:
		"tree":
			if Relief.atlas:
				var tile := Vector2(thing.picture % 8, floori(thing.picture / 8.0)) * Sprites.TILE
				on.draw_texture_rect_region(Relief.atlas, Rect2(at - Vector2(big * 0.5, big * 0.88), Vector2(big, big)), Rect2(tile, Vector2(Sprites.TILE, Sprites.TILE)))
		"park", "car_park", "square", "construction":
			Building.paint(on, thing.kind, 0, at, big)
		"lamp":
			var top := at - Vector2(0, big)
			on.draw_line(at, top, Color("3d444b"), 0.42, true)
			on.draw_line(at, at - Vector2(0, 0.9), Color("3d444b"), 0.8, true)
			on.draw_line(top, top + Vector2(1.7, 0.1), Color("3d444b"), 0.34, true)
			on.draw_circle(top + Vector2(1.7, 0.5), 1.3, Color(1, 0.9, 0.6, 0.18), true, -1, true)
			on.draw_circle(top + Vector2(1.7, 0.35), 0.42, Color("ffe9a8"), true, -1, true)


func _start_cars() -> void:
	var dice := RandomNumberGenerator.new()
	dice.seed = 5
	_cars = _cars.filter(func(c): return _ways.has(c.from) and c.to in _ways[c.from])
	var corners := _ways.keys()
	while corners and _cars.size() < mini(90, _streets.size()):
		var from: Vector2i = corners[dice.randi() % corners.size()]
		_cars.append({"from": from, "to": _ways[from][dice.randi() % _ways[from].size()], "gone": dice.randf_range(BEND, BLOCK - BEND),
			"fast": dice.randf_range(13, 21), "kind": dice.randi() % 8 if dice.randf() < 0.72 else dice.randi_range(8, 11)})
	for c in _cars:
		if not c.has("next") or not c.next in _ways[c.to]:
			c.next = _turn(c)
	_traffic.queue_redraw()


func _process(delta: float) -> void:
	if still or _cars.is_empty() or get_global_transform().x.length() < 0.9:
		return
	var lanes := {}
	var busy := {}  # crossings with a car on them; the others wait
	for c in _cars:
		if c.gone > _stop(c):
			busy[c.to] = true
		elif c.gone < BEND + LONG[c.kind] / 2:
			busy[c.from] = true
		var lane := [c.from, c.to]
		if not lanes.has(lane):
			lanes[lane] = []
		lanes[lane].append(c)
	for lane in lanes.values():
		lane.sort_custom(func(a, b): return a.gone > b.gone)
	for lane in lanes.values():
		var ahead := INF
		for c in lane:  # nobody drives into the car in front, also not into the last one behind the crossing
			var beyond: Array = lanes.get([c.to, c.next], [])
			if beyond:
				ahead = minf(ahead, BLOCK + beyond[-1].gone - LONG[beyond[-1].kind] / 2)
			var turning: bool = c.gone > BLOCK - BEND and c.next - c.to != c.to - c.from
			var half: float = LONG[c.kind] / 2
			var to := minf(c.gone + c.fast * delta * (0.6 if turning else 1.0), ahead - half - 2)
			if c.gone <= _stop(c) and to > _stop(c):
				if busy.has(c.to):
					to = _stop(c)
				else:
					busy[c.to] = true
			c.gone = maxf(c.gone, to)
			ahead = c.gone - half
	for c in _cars:
		if c.gone > BLOCK + BEND:
			c.gone -= BLOCK
			c.from = c.to
			c.to = c.next
			c.next = _turn(c)
	_traffic.queue_redraw()


## Where a car waits in front of a crossing.
func _stop(c: Dictionary) -> float:
	return BLOCK - BEND - LONG[c.kind] / 2


## Where a car goes after the next crossing. It turns back only at the end of a road.
func _turn(c: Dictionary) -> Vector2i:
	var ways: Array = _ways[c.to].filter(func(n): return n != c.from)
	return ways.pick_random() if ways else c.from


## The place of a car on the plan and the way it looks. It keeps to the right and takes crossings in a curve.
func _drive(c: Dictionary) -> Array:
	var way := Vector2(c.to - c.from)
	var right := -way.orthogonal() * LANE
	if c.gone <= BLOCK - BEND:
		return [_corner(c.from) + way * c.gone + right, way]
	var after := Vector2(c.next - c.to)
	var a := _corner(c.to) - way * BEND + right
	var b := _corner(c.to) + after * BEND - after.orthogonal() * LANE
	var t: float = (c.gone - BLOCK + BEND) / (2 * BEND)
	var pull := BEND * 0.75
	return [a.bezier_interpolate(a + way * pull, b - after * pull, b, t), a.bezier_derivative(a + way * pull, b - after * pull, b, t)]


func _draw_cars() -> void:
	var seen := []
	for c in _cars:
		var spot := _drive(c)
		seen.append([_plan * spot[0], posmod(roundi(spot[1].angle() / TAU * 16), 16), c.kind])
	seen.sort_custom(func(a, b): return a[0].y < b[0].y)
	for it in seen:
		_traffic.draw_texture_rect_region(VEHICLES, Rect2(it[0] - Vector2(CAR, CAR) * Vector2(0.5, 74 / 128.0), Vector2(CAR, CAR)), Rect2(it[1] * 128, it[2] * 128, 128, 128))
