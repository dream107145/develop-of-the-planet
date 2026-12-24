extends Node2D
## A country's towns on the map, in map units: buildings, work in progress and free places. `Town` adds the streets
## and `Roads` what connects the towns. Places of new town 1 have the numbers from 1000 on, and so on.

signal built(places: Array, roads: Array)

const UI := preload("res://ui.gd")
const Building := preload("res://view/building.gd")
const Town := preload("res://view/town.gd")
const Roads := preload("res://view/roads.gd")
const WIDE := 53.0
const TOWN := Vector2(370, 370 * Building.FLAT)  # from the middle of a new town to its edge
var center := Vector2.INF  # the capital
var signs: Array = []  # where the deposits are
var relief: RefCounted
var still := false:
	set(on):
		still = on
		for t in towns:
			t.still = on
var towns: Array = [Town.new()]  # the capital first
var town: Town:
	get: return towns[0]
var roads := Roads.new()
var names := ["the capital"]
var here := 0  # the town that the player looks at
var founding := false  # the player is choosing land for a new town
var site := Vector2.INF
var places := {}  # plot -> where it is
var chosen := -1
var hovered := -1
var ghost := ""  # a building type while the player is choosing a place for it
var fit := Callable()  # moves places off the water
var _mark := Node2D.new()  # around the plot below the mouse
var _bars := Node2D.new()  # progress of the work, above all buildings
var _zoom := 1.0
var _given := 0
var _sites: Array = []  # towns under construction
var _hidden := {}  # free places that another town has taken
var _new_town := {}
var _spots := {}
var _numbers := [0]  # of the towns, as in the numbers of their places
var _share := {}
var _stopped := {}


func _init() -> void:
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	add_child(roads)
	add_child(town)
	add_child(_mark)
	add_child(_bars)
	_mark.draw.connect(_draw_mark)
	_bars.draw.connect(_draw_bars)


func show_state(state: Dictionary) -> void:
	_new_town = state.get("new_town", {})
	var listed: Array = state.get("towns", [])
	var ready_: Array = listed.filter(func(t): return t.project == null)
	_sites = listed.filter(func(t): return t.project != null)
	if [state.plot_places, ready_].hash() != _given:
		_given = [state.plot_places, ready_].hash()
		_place_all(state, ready_)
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
	_hide_taken()
	queue_redraw()
	_bars.queue_redraw()
	var changed := false
	for n in towns.size():
		var own := {}
		for plot in places:
			if _town_of(plot) == n and not _hidden.has(plot):
				own[plot] = places[plot]
		changed = towns[n].show_town(own, _spots.keys()) or changed
	if changed:
		var ground: Array = []
		for t in towns:
			ground.append_array(t.ground)
		roads.relief = relief
		roads.find(Roads.plan_of(center), towns.map(func(t): return t.corners()), signs, ground)
		built.emit(ground, roads.lines)


func _place_all(state: Dictionary, listed: Array) -> void:
	places = {}
	var capital: Array = fit.call(state.plot_places, int(state.plots.total)) if fit.is_valid() else state.plot_places.slice(0, int(state.plots.total))
	for n in capital.size():
		places[n] = Vector2(capital[n][0], capital[n][1])
	while towns.size() > 1:
		towns.pop_back().free()
	names = ["the capital"]
	town.center = center
	town.relief = relief
	_numbers = [0]
	for t in listed:
		var spots: Array = fit.call(t.places, int(_new_town.places), true) if fit.is_valid() else t.places.slice(0, int(_new_town.places))
		for n in spots.size():
			places[int(t.id) * 1000 + n] = Vector2(spots[n][0], spots[n][1])
		var next := Town.new()
		next.center = Vector2(t.x, t.y)
		next.relief = relief
		next.still = still
		towns.append(next)
		names.append(t.name)
		_numbers.append(int(t.id))
		add_child(next)
		move_child(next, 1)
	here = mini(here, towns.size() - 1)


func _town_of(plot: int) -> int:
	return _numbers.find(floori(plot / 1000.0))


## Where two towns meet, a building keeps its place and free places give way. The capital gives way to new towns.
func _hide_taken() -> void:
	_hidden = {}
	if towns.size() < 2:
		return
	for plot in places:
		if _spots.has(plot):
			continue
		var mine := _town_of(plot)
		for n in range(1, towns.size()):
			if mine == 0 and ((places[plot] - towns[n].center) / TOWN).length() < 1.15:
				_hidden[plot] = true
	for n in range(1, towns.size()):
		var close: Array = _spots.keys().filter(func(plot): return places.has(plot) and _town_of(plot) != n and ((places[plot] - towns[n].center) / TOWN).length() < 1.4)
		for plot in places if close else {}:
			if _town_of(plot) == n and not _spots.has(plot):
				for other in close:
					var away: Vector2 = (places[other] - places[plot]).abs()
					if away.x + away.y / Building.FLAT < Town.PLOT * 1.5:
						_hidden[plot] = true


func place(n: int) -> Vector2:
	return places[n]


## The name of a place for people.
func title(n: int) -> String:
	var number := n % 1000 + 1
	return "Plot %d" % number if n < 1000 else "Plot %d in %s" % [number, names[_town_of(n)]]


func at(point: Vector2) -> int:
	var best := -1
	var least := Town.PLOT / 2
	for n in places:
		var away: Vector2 = (point - places[n]).abs()
		var far := away.x + away.y / Building.FLAT
		if far < least and not _hidden.has(n):
			least = far
			best = n
	return best


func spot(n: int) -> Dictionary:
	return _spots.get(n, {})


## The next free place in the same town, or in the town the player looks at; elsewhere only if that is full.
func first_free(after := -1) -> int:
	var home := _town_of(after) if after >= 0 else here
	var free: Array = places.keys().filter(func(n): return not _spots.has(n) and not _hidden.has(n))
	var near: Array = free.filter(func(n): return _town_of(n) == home)
	for n in near:
		if n > after:
			return n
	return near[0] if near else free[0] if free else -1


## Remember which town is in the middle of the view.
func look(point: Vector2) -> void:
	for n in towns.size():
		if towns[n].center.distance_to(point) < towns[here].center.distance_to(point):
			here = n


## Why no town can stand on this ground, or nothing. The server checks the borders and the distances.
func refuses(point: Vector2) -> String:
	if relief == null or relief.coast == null:
		return ""
	for x in [-60, 0, 60]:
		for y in [-32, 0, 32]:
			if absf(x) / 60 + absf(y) / 32.0 < 1.5 and (relief.is_wet(point + Vector2(x, y)) or not relief.is_land(point + Vector2(x, y))):
				return "There is water here. Choose dry land for the town square."
	if relief.look(point).r * 100 > 34:
		return "The mountains are too steep here. Choose lower ground."
	return ""


## Streets of all towns and roads between them meet if every town stands on the same grid.
func on_grid(point: Vector2) -> Vector2:
	var plan := Roads.plan_of(center)
	return (plan * ((plan.affine_inverse() * point / Roads.STEP).round() * Roads.STEP)).round()


func found(on: bool, at_place := Vector2.INF) -> void:
	founding = on
	site = at_place
	_mark.queue_redraw()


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
	var order: Array = []
	for t in towns:
		order.append_array(t.things.map(func(it): return [it.at.y, -1, it]))
	for t in _sites:
		order.append([float(t.y), -1, {"kind": "construction", "at": Vector2(t.x, t.y), "big": 110.0}])
	for n in places:
		if (ghost or _spots.has(n)) and not _hidden.has(n):
			order.append([places[n].y, n, null])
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
	if founding:
		_draw_founding()
	for n in [hovered, chosen]:
		if n >= 0 and places.has(n) and (_spots.has(n) or ghost):
			var ring := Building.diamond(place(n), WIDE * 1.06)
			ring.append(ring[0])
			_mark.draw_polyline(ring, UI.TEAL if n == chosen else Color(1, 1, 1, 0.8), 1.8, true)


## Where no town may stand because another is near, and the ground of the new one.
func _draw_founding() -> void:
	for n in towns.size() + _sites.size():
		var middle: Vector2 = towns[n].center if n < towns.size() else Vector2(_sites[n - towns.size()].x, _sites[n - towns.size()].y)
		var far: float = _new_town.from_town if n else _new_town.from_capital
		_oval(middle, Vector2(far, far * Building.FLAT), UI.BAD, 0.10)
	if site != Vector2.INF:
		_oval(site, TOWN, UI.TEAL, 0.20)
		Building.paint(_mark, "square", 0, site, Town.SQUARE)


func _oval(middle: Vector2, wide: Vector2, color: Color, share: float) -> void:
	var edge := PackedVector2Array()
	for n in 73:
		edge.append(middle + Vector2.from_angle(n / 72.0 * TAU) * wide)
	_mark.draw_colored_polygon(edge.slice(0, 72), Color(color, share))
	_mark.draw_polyline(edge, Color(color, 0.75), 2.0 / _zoom, true)


func _process(_delta: float) -> void:
	var zoom := get_global_transform().x.length()
	if zoom != _zoom:
		_zoom = zoom
		_bars.queue_redraw()
		if founding:
			_mark.queue_redraw()


## The bars keep their size on the screen: a slim one from far away, and one with the percentage from close by.
func _draw_bars() -> void:
	var wide := WIDE * _zoom
	if wide < 24:
		return
	var works: Array = _sites.map(func(t): return [t.project, Vector2(t.x, t.y + 24)])
	for n in _spots:
		if _spots[n].project != null and places.has(n):
			works.append([_spots[n].project, places[n] + Vector2(0, WIDE * 0.2)])
	for work in works:
		var share: float = clampf(_share.get(int(work[0]), 0.0), 0, 1)
		_bars.draw_set_transform(work[1], 0, Vector2.ONE / _zoom)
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
