extends Node2D
## A country's town on the map, in map units: buildings, work in progress and free places. `Town` adds the streets.

signal built(places: Array, roads: Array)

const UI := preload("res://ui.gd")
const Building := preload("res://view/building.gd")
const Town := preload("res://view/town.gd")
const WIDE := 53.0
var town := Town.new()
var places: Array = []
var chosen := -1
var hovered := -1
var ghost := ""  # a building type while the player is choosing a place for it
var fit := Callable()  # moves places off the water
var _mark := Node2D.new()  # around the plot below the mouse
var _given := 0
var _spots := {}
var _share := {}
var _stopped := {}


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(town)
	add_child(_mark)
	_mark.draw.connect(_draw_mark)


func show_state(state: Dictionary) -> void:
	if state.plot_places.hash() != _given:
		_given = state.plot_places.hash()
		places = fit.call(state.plot_places, int(state.plots.total)) if fit.is_valid() else state.plot_places.slice(0, int(state.plots.total))
	_spots = {}
	_share = {}
	_stopped = {}
	for p in state.projects:
		_share[int(p.id)] = p.hours_done / maxf(1, p.hours)
	for b in state.buildings:
		if b.running_percent < 1:
			_stopped[b.type] = true
	for spot in state.on_plots:
		_spots[int(spot.plot)] = spot
	queue_redraw()
	if town.show_town(places, _spots.keys()):
		built.emit(town.ground, town.roads)


func place(n: int) -> Vector2:
	return Vector2(places[n][0], places[n][1])


func at(point: Vector2) -> int:
	var best := -1
	var least := Town.PLOT / 2
	for n in places.size():
		var away := (point - place(n)).abs()
		var far := away.x + away.y / Building.FLAT
		if far < least:
			least = far
			best = n
	return best


func spot(n: int) -> Dictionary:
	return _spots.get(n, {})


func first_free(after := -1) -> int:
	for step in places.size():
		var n := posmod(after + 1 + step, places.size())
		if not _spots.has(n):
			return n
	return -1


func hover(n: int) -> void:
	if n != hovered:
		hovered = n
		_mark.queue_redraw()


func choose(n: int, preview := "") -> void:
	chosen = n
	ghost = preview
	queue_redraw()
	_mark.queue_redraw()


func _draw() -> void:
	var order: Array = town.things.map(func(t): return [t.at.y, -1, t])
	for n in places.size():
		if ghost or _spots.has(n):
			order.append([float(places[n][1]), n, null])
	order.sort_custom(func(a, b): return a[0] < b[0])  # what is further away first
	for item in order:
		var n: int = item[1]
		if n < 0:
			Town.paint(self, item[2])
			continue
		var here := place(n)
		if not _spots.has(n):
			if ghost and n == chosen:
				Building.paint(self, ghost, 0, here, WIDE)
				draw_colored_polygon(Building.diamond(here, WIDE), Color(UI.TEAL, 0.25))
			elif ghost:
				draw_colored_polygon(Building.diamond(here, WIDE * 0.9), Color(UI.TEAL, 0.22))
				var edge := Building.diamond(here, WIDE * 0.9)
				edge.append(edge[0])
				draw_polyline(edge, Color(UI.TEAL, 0.75), 1.2, true)
			continue
		var it: Dictionary = _spots[n]
		if it.level >= 0:
			Building.paint(self, it.type, int(it.level), here, WIDE)
			if _stopped.has(it.type):
				Building.paint_stop(self, here, WIDE)
		if it.project != null:
			Building.paint_work(self, here, WIDE, _share.get(int(it.project), 0.0), it.level < 0)


func _draw_mark() -> void:
	for n in [hovered, chosen]:
		if n >= 0 and n < places.size() and (_spots.has(n) or ghost):
			var ring := Building.diamond(place(n), WIDE * 1.06)
			ring.append(ring[0])
			_mark.draw_polyline(ring, UI.TEAL if n == chosen else Color(1, 1, 1, 0.8), 1.8, true)
