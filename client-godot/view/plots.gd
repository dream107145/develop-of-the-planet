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
var _bars := Node2D.new()  # progress of the work, above all buildings
var _zoom := 0.0
var _given := 0
var _spots := {}
var _share := {}
var _stopped := {}


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(town)
	add_child(_mark)
	add_child(_bars)
	_mark.draw.connect(_draw_mark)
	_bars.draw.connect(_draw_bars)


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
	_bars.queue_redraw()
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


func _process(_delta: float) -> void:
	var zoom := get_global_transform().x.length()
	if zoom != _zoom:
		_zoom = zoom
		_bars.queue_redraw()


## The bars keep their size on the screen: a slim one from far away, and one with the percentage from close by.
func _draw_bars() -> void:
	var wide := WIDE * _zoom
	if wide < 24:
		return
	for n in _spots:
		var it: Dictionary = _spots[n]
		if it.project == null or n >= places.size():
			continue
		var share: float = clampf(_share.get(int(it.project), 0.0), 0, 1)
		_bars.draw_set_transform(place(n) + Vector2(0, WIDE * 0.2), 0, Vector2.ONE / _zoom)
		if wide < 120:
			var slim := Rect2(-wide * 0.3, -3, wide * 0.6, 6)
			_bars.draw_style_box(UI.box(Color(UI.BACK, 0.85), Color.TRANSPARENT, 0, 3), slim)
			_draw_fill(slim.grow(-1), share)
			continue
		var pill := Rect2(-59, -13, 118, 26)
		var back := UI.box(Color(UI.BACK, 0.9), Color(UI.TEAL, 0.55), 1, 13)
		back.shadow_color = Color(0, 0, 0, 0.35)
		back.shadow_size = 5
		_bars.draw_style_box(back, pill)
		var track := Rect2(-47, -3.5, 60, 7)
		_bars.draw_style_box(UI.box(Color(1, 1, 1, 0.13), Color.TRANSPARENT, 0, 4), track)
		_draw_fill(track, share)
		_bars.draw_string(ThemeDB.fallback_font, Vector2(16, 5), "%d%%" % floori(share * 100), HORIZONTAL_ALIGNMENT_CENTER, 38, 13, UI.TEXT)
	_bars.draw_set_transform(Vector2.ZERO)


## The finished part: round ends, from deep to bright teal, with a small light at its tip.
func _draw_fill(track: Rect2, share: float) -> void:
	if share <= 0:
		return
	var r := track.size.y / 2
	var from := track.position + Vector2(r, r)
	var to := from + Vector2((track.size.x - 2 * r) * share, 0)
	var edge := PackedVector2Array()
	var colors := PackedColorArray()
	for n in 18:
		var turn := PI / 2 + PI * (n % 9) / 8 + (PI if n > 8 else 0.0)
		edge.append((from if n < 9 else to) + Vector2.from_angle(turn) * r)
		colors.append(Color("1c8f9c") if n < 9 else Color("6ff5e2"))
	_bars.draw_polygon(edge, colors)
	edge.append(edge[0])
	colors.append(colors[0])
	_bars.draw_polyline_colors(edge, colors, 0.8, true)
	_bars.draw_circle(to, r * 1.9, Color(UI.TEAL, 0.22), true, -1, true)
	_bars.draw_circle(to, r * 0.6, Color(1, 1, 1, 0.9), true, -1, true)
