extends Control
## The interactive map: drag to move, wheel or +/- to zoom, double-click to go closer, click or arrow keys to choose.

signal chosen(slot: int)
signal plot_chosen(plot: int)
signal ground_chosen(place: Vector2)  # while the player looks for a place for a new town
signal moved

const UI := preload("res://ui.gd")
const Flag := preload("res://view/flag.gd")
const World := preload("res://view/world.gd")
const CLOSEST := 14.0  # a few trees fill the screen
const MARKS := {"forest": Color("2f9e4f"), "iron": Color("c4603f"), "stone": Color("aab4bb"), "fuel": Color("2a2d33")}
var world: World
var charters: Array = []
var selected := -1
var mine := -1
var hovered := -1
var resources := true
var inset := Vector4.ZERO:  # left, top, right, bottom space covered by panels
	set(space):
		inset = space
		_redraw()
var routes: Array = []:  # {slot, incoming}: goods travelling to or from `mine`
	set(list):
		routes = list
		_redraw()
var still := false:
	set(on):
		still = on
		world.still = on
		if plots:
			plots.still = on
var plots: Node2D  # one country's buildings, if they are shown
var _zoom := 0.0
var _center := Vector2.ZERO
var _marks := Node2D.new()
var _labels := Control.new()
var _press := Vector2.INF
var _dragged := false
var _move: Tween
var _wanted := func(): return [Vector2(world.data.width, world.data.height) / 2, _least()]
var _aimed := true
var _tints := Node2D.new()
var _zoom_to := 0.0  # the wheel asked for this zoom; the view follows smoothly
var _fixed := Vector2.ZERO  # the place on the screen that stays where it is
var _glide_on := Vector2.ZERO  # the map keeps moving a little after a quick drag
var _moved_at := 0


func _init(map: Dictionary) -> void:
	clip_contents = true
	focus_mode = Control.FOCUS_ALL
	world = World.new(map)
	_center = Vector2(map.width, map.height) / 2
	add_child(world)
	world.add_child(_tints)
	world.add_child(_marks)
	_marks.draw.connect(_draw_marks)
	_labels.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_labels.set_anchors_preset(Control.PRESET_FULL_RECT)
	add_child(_labels)
	_labels.draw.connect(_draw_labels)
	resized.connect(func():
		if _aimed:  # nobody has moved the map yet, so keep showing what the screen asked for
			var now: Array = _wanted.call()
			_aim(now[0], now[1])
			_aimed = true
		else:
			_place())
	mouse_exited.connect(func(): _hover(-1))
	world.shown_again.connect(_place)
	focus_entered.connect(_labels.queue_redraw)
	focus_exited.connect(_labels.queue_redraw)


## Show the buildings of `mine`. They can then be clicked.
func set_plots(node: Node2D) -> void:
	plots = node
	world.add_child(plots)
	plots.fit = world.relief.fit if world.relief else Callable()
	plots.relief = world.relief
	plots.still = still
	var home: Dictionary = world.data.regions[mine]
	plots.center = Vector2(home.center[0], home.center[1])
	plots.signs = home.deposit_places.values().map(func(p): return Vector2(p[0], p[1]))
	plots.built.connect(world.build_on)


func show_countries(list: Array) -> void:
	charters = list
	for old in _tints.get_children():
		old.free()
	for c in charters:
		if c.claimed:
			var tint: Polygon2D = world.area(int(c.slot))
			tint.color = Color(Color(c.country.flag.colors[0]), 0.20 if c.country.computer else 0.42)
			_tints.add_child(tint)
	_redraw()


func select(slot: int) -> void:
	selected = slot
	_redraw()


func _open() -> Rect2:
	return Rect2(inset.x, inset.y, maxf(100, size.x - inset.x - inset.z), maxf(100, size.y - inset.y - inset.w))


func _least() -> float:
	var free := _open().size
	var all := world.land.grow(300).size
	return minf(free.x / all.x, free.y / all.y)


## The part of the planet that panels do not cover.
func in_view() -> Rect2:
	var open := _open()
	return Rect2((open.position - world.position) / _zoom, open.size / _zoom)


func go_to(place: Vector2) -> void:
	_aim(place, _zoom)


func _place() -> void:
	_zoom = clampf(_zoom, _least(), CLOSEST)
	var half := _open().size / _zoom / 2  # the sea outside the outermost coasts needs no more than a margin
	var room := world.land.grow(300)
	for axis in 2:
		if room.size[axis] <= half[axis] * 2:
			_center[axis] = room.get_center()[axis]
		else:
			_center[axis] = clampf(_center[axis], room.position[axis] + half[axis], room.end[axis] - half[axis])
	world.scale = Vector2.ONE * _zoom
	world.position = _open().get_center() - _center * _zoom
	world.show_part(Rect2(-world.position / _zoom, size / _zoom), _zoom)
	_tints.modulate.a = lerpf(1.0, 0.0, smoothstep(0.09, 0.32, _zoom))  # close up, the land itself matters
	_redraw()
	moved.emit()


func _redraw() -> void:
	_marks.queue_redraw()
	_labels.queue_redraw()


func _aim(center: Vector2, zoom: float) -> void:
	_aimed = false
	_zoom_to = 0.0
	if _move:
		_move.kill()
	_center = center
	_zoom = zoom
	_place()


func _glide(wanted: Callable) -> void:
	_wanted = wanted
	var center: Vector2 = wanted.call()[0]
	var zoom: float = wanted.call()[1]
	_zoom_to = 0.0
	_glide_on = Vector2.ZERO
	if still or _zoom == 0.0 or size.x < 200:
		_aim(center, zoom)
		_aimed = true
		return
	_aimed = true
	if _move:
		_move.kill()
	var from := [_center, _zoom]
	_move = create_tween().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_move.tween_method(func(t: float):
		_center = from[0].lerp(center, t)
		_zoom = from[1] * pow(zoom / from[1], t)
		_place(), 0.0, 1.0, 0.6)


func show_all() -> void:
	_glide(func(): return [world.land.get_center(), _least()])


## A first look that fills the whole height, around one country if there is one.
func show_wide(slot := -1) -> void:
	_glide(func():
		var free := _open().size
		var zoom := maxf(free.y / world.land.size.y, free.x / world.land.size.x)
		return [world.land.get_center() if slot < 0 else world.bounds[slot].get_center(), zoom * (1.15 if slot < 0 else 1.8)])


## Fill about `share` of the free space with one country.
func focus_on(slot: int, share := 0.6, others: Array = []) -> void:
	var area := Rect2(world.borders[slot][0], Vector2.ZERO)
	for s in [slot] + others:
		for point in world.borders[s]:
			area = area.expand(point)
	_glide(func():
		var free := _open().size * share
		return [area.get_center(), minf(free.x / area.size.x, free.y / area.size.y)])


## The capital and all the buildings around it.
func focus_town(slot: int) -> void:
	_glide(func():
		if plots == null or plots.towns[plots.here].ground.is_empty():
			return [Vector2(world.data.regions[slot].center[0], world.data.regions[slot].center[1]), 1.9]
		var town: Rect2 = plots.towns[plots.here].bounds()
		var free := _open().size * 0.88
		return [town.get_center(), clampf(minf(free.x / town.size.x, free.y / town.size.y), 0.6, 2.4)])


func zoom_by(factor: float, at := Vector2.INF) -> void:
	if at == Vector2.INF:
		at = _open().get_center()
	var zoom := clampf((_zoom_to if _zoom_to else _zoom) * factor, _least(), CLOSEST)
	_glide_on = Vector2.ZERO
	if still:
		_zoom_around(at, zoom)
		return
	if _move:
		_move.kill()
	_aimed = false
	_zoom_to = zoom
	_fixed = at


func _zoom_around(at: Vector2, zoom: float) -> void:
	var under := (at - world.position) / _zoom
	_aim(under - (at - _open().get_center()) / zoom, zoom)


func _process(delta: float) -> void:
	if _zoom_to:
		var wanted := _zoom_to
		var next := _zoom * pow(wanted / _zoom, 1 - exp(-delta * 13))
		var there := absf(next / wanted - 1) < 0.002
		_zoom_around(_fixed, wanted if there else next)
		_zoom_to = 0.0 if there else wanted
	elif _glide_on.length() > 12:
		_aim(_center - _glide_on * delta / _zoom, _zoom)
		_glide_on *= exp(-delta * 5)


func slot_at(place: Vector2) -> int:
	var p := (place - world.position) / _zoom
	for slot in world.borders.size():
		if world.bounds[slot].has_point(p) and Geometry2D.is_point_in_polygon(p, world.borders[slot]):
			return slot
	return -1


func plot_at(place: Vector2) -> int:
	return plots.at((place - world.position) / _zoom) if plots else -1


func screen_center(slot: int) -> Vector2:
	var c: Array = world.data.regions[slot].center
	return world.position + Vector2(c[0], c[1]) * _zoom


func _hover(slot: int) -> void:
	if slot != hovered:
		hovered = slot
		_marks.queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				_press = event.position
				_dragged = false
				_glide_on = Vector2.ZERO
				if event.double_click:
					zoom_by(2.2, event.position)
				grab_focus(true)
			else:
				if not _dragged and _press != Vector2.INF:
					var plot := plot_at(event.position)
					var slot := slot_at(event.position)
					if plots and plots.founding:
						ground_chosen.emit((event.position - world.position) / _zoom)
					elif plot >= 0:
						plot_chosen.emit(plot)
					elif slot >= 0:
						chosen.emit(slot)
				_press = Vector2.INF
				if still or Time.get_ticks_msec() - _moved_at > 60:
					_glide_on = Vector2.ZERO  # the hand had stopped before letting go
			accept_event()
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			var by := pow(1.45, event.factor if event.factor else 1.0)
			zoom_by(by if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1 / by, event.position)
			accept_event()
	elif event is InputEventMagnifyGesture:
		zoom_by(event.factor, event.position)
	elif event is InputEventPanGesture:
		_aim(_center + event.delta * 14 / _zoom, _zoom)
	elif event is InputEventMouseMotion:
		if _press != Vector2.INF:
			if event.position.distance_to(_press) > 5:
				_dragged = true
			if _dragged:
				_aim(_center - event.relative / _zoom, _zoom)
				_glide_on = _glide_on.lerp(event.velocity.limit_length(3500), 0.5)
				_moved_at = Time.get_ticks_msec()
		else:
			_hover(slot_at(event.position))
			if plots:
				plots.hover(plot_at(event.position))
	elif event is InputEventKey and event.pressed:
		var way: Vector2 = {KEY_LEFT: Vector2.LEFT, KEY_RIGHT: Vector2.RIGHT, KEY_UP: Vector2.UP, KEY_DOWN: Vector2.DOWN}.get(event.keycode, Vector2.ZERO)
		if way != Vector2.ZERO:
			_step(way)
			accept_event()
		elif event.keycode in [KEY_PLUS, KEY_EQUAL, KEY_KP_ADD]:
			zoom_by(1.3)
		elif event.keycode in [KEY_MINUS, KEY_KP_SUBTRACT]:
			zoom_by(1 / 1.3)


func _step(way: Vector2) -> void:
	if selected < 0:
		chosen.emit(0)
		return
	var from := screen_center(selected)
	var best := -1
	var least := INF
	for slot in world.borders.size():
		var d := screen_center(slot) - from
		if slot != selected and d.normalized().dot(way) > 0.6 and d.length() < least:
			least = d.length()
			best = slot
	if best >= 0:
		chosen.emit(best)


func _draw_marks() -> void:
	if _zoom == 0.0:
		return
	var px := 1.0 / _zoom
	var seen := Rect2(-world.position / _zoom, size / _zoom)
	var lines := world.rough if _zoom < 0.25 else world.borders
	for n in world.borders.size():
		if seen.intersects(world.bounds[n]):
			_marks.draw_polyline(lines[n], Color(0.04, 0.07, 0.07, 0.42), 4.2 * px, true)
	for n in world.borders.size():
		if seen.intersects(world.bounds[n]):
			_marks.draw_polyline(lines[n], Color(0.93, 0.91, 0.82, 0.62), 1.4 * px, true)
	for r in routes:
		_draw_route(r, px)
	if hovered >= 0 and hovered != selected:
		_marks.draw_polyline(world.borders[hovered], Color(1, 1, 1, 0.8), 2.0 * px, true)
	if mine >= 0:
		_marks.draw_polyline(world.borders[mine], UI.GOLD, 4.0 * px, true)
	if selected >= 0:
		_marks.draw_polyline(world.borders[selected], Color(UI.TEAL, 0.28), 11.0 * px, true)
		_marks.draw_polyline(world.borders[selected], UI.TEAL, 3.0 * px, true)


## An arc from the seller to the buyer, with arrow heads along it.
func _draw_route(r: Dictionary, px: float) -> void:
	var spots := [r.slot, mine].map(func(slot): return Vector2(world.data.regions[slot].center[0], world.data.regions[slot].center[1]))
	var from: Vector2 = spots[0 if r.incoming else 1]
	var to: Vector2 = spots[1 if r.incoming else 0]
	var bend := (from + to) / 2 + (to - from).orthogonal() * 0.18
	var line := PackedVector2Array()
	for n in 33:
		var t := n / 32.0
		line.append(from.lerp(bend, t).lerp(bend.lerp(to, t), t))
	var color: Color = UI.TEAL if r.incoming else UI.GOLD
	_marks.draw_polyline(line, Color(0.02, 0.05, 0.08, 0.8), 7 * px, true)
	_marks.draw_polyline(line, color, 3.5 * px, true)
	for n in [10, 18, 26]:
		var way := (line[n + 1] - line[n]).normalized() * 12 * px
		_marks.draw_colored_polygon([line[n] + way, line[n] - way * 0.5 + way.orthogonal() * 0.8, line[n] - way * 0.5 - way.orthogonal() * 0.8], color)


func _draw_labels() -> void:
	if charters.is_empty() or _zoom == 0.0:
		return
	var font := get_theme_default_font()
	var used: Array[Rect2] = []  # names that would cover another one wait until the player zooms in
	var order := charters.duplicate()
	var weight := func(c): return 3 if c.slot in [selected, mine] else 2 if c.claimed and not c.country.computer else 1 if c.claimed else 0
	order.sort_custom(func(a, b): return weight.call(a) > weight.call(b) or weight.call(a) == weight.call(b) and a.slot < b.slot)
	for c in order:
		var at := screen_center(c.slot)
		if not Rect2(Vector2.ZERO, size).grow(80).has_point(at):
			continue
		if c.slot == mine and plots and _zoom > 0.25:
			continue  # the top bar names this country, and its buildings need the space
		if resources and (_zoom > 0.105 or c.slot == selected):
			var places: Dictionary = world.data.regions[c.slot].deposit_places
			for kind in places:
				mark(_labels, kind, world.position + world.raised(Vector2(places[kind][0], places[kind][1])) * _zoom, 11.0)
		var big: bool = c.slot in [selected, mine]
		var text: String = c.country.name if c.claimed else c.land_name
		var points := 19 if big else 13 if _zoom < 0.068 else 16
		var high := 0.0
		if c.claimed:
			var w := 34.0 if big else 27.0
			Flag.paint(_labels, Rect2(at + Vector2(-w / 2, -w * 0.62 - 9), Vector2(w, w * 0.62)), c.country.flag)
			high = 6.0
		var spot := at + Vector2(-110, high + points * 0.4)
		var wide := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, points).x
		var run: bool = c.claimed and c.country.computer
		var place := Rect2(at.x - wide / 2, spot.y - points, wide, points + (18 if run else 4))
		if c.claimed:
			place = place.expand(Vector2(at.x, at.y - 28))
		if not big and used.any(func(other): return other.intersects(place)):
			continue
		used.append(place)
		_labels.draw_string_outline(font, spot, text, HORIZONTAL_ALIGNMENT_CENTER, 220, points, 5, Color(0.02, 0.05, 0.08, 0.9))
		_labels.draw_string(font, spot, text, HORIZONTAL_ALIGNMENT_CENTER, 220, points, UI.TEXT if c.claimed or big else Color("e9e2c8"))
		if run:
			_labels.draw_string_outline(font, spot + Vector2(0, 14), "Computer", HORIZONTAL_ALIGNMENT_CENTER, 220, 12, 4, Color(0.02, 0.05, 0.08, 0.9))
			_labels.draw_string(font, spot + Vector2(0, 14), "Computer", HORIZONTAL_ALIGNMENT_CENTER, 220, 12, Color("c9d3df"))
	if plots and _zoom > 0.1 and _zoom < 3:  # the new towns by name
		for n in range(1, plots.towns.size()):
			var at: Vector2 = world.position + (plots.towns[n].center - Vector2(0, 70)) * _zoom + Vector2(-110, -6)
			_labels.draw_string_outline(font, at, plots.names[n], HORIZONTAL_ALIGNMENT_CENTER, 220, 16, 5, Color(0.02, 0.05, 0.08, 0.9))
			_labels.draw_string(font, at, plots.names[n], HORIZONTAL_ALIGNMENT_CENTER, 220, 16, UI.GOLD)
	if has_focus(true):  # only while the keyboard is in use
		_labels.draw_rect(_open().grow(-2), Color(UI.GOLD, 0.7), false, 2.0)


## A deposit sign. The shapes differ, so colour is never the only clue.
static func mark(on: CanvasItem, kind: String, at: Vector2, r: float) -> void:
	on.draw_circle(at, r + 1.5, Color(0.02, 0.05, 0.08, 0.9), true, -1, true)
	on.draw_circle(at, r, MARKS[kind], true, -1, true)
	var ink := Color.WHITE if kind != "stone" else Color("16222c")
	match kind:
		"forest":
			on.draw_colored_polygon([at + Vector2(0, -r * 0.7), at + Vector2(r * 0.5, r * 0.25), at + Vector2(-r * 0.5, r * 0.25)], ink)
			on.draw_line(at, at + Vector2(0, r * 0.65), ink, r * 0.2)
		"iron":
			on.draw_colored_polygon([at + Vector2(-r * 0.65, r * 0.4), at + Vector2(-r * 0.35, -r * 0.35), at + Vector2(r * 0.35, -r * 0.35), at + Vector2(r * 0.65, r * 0.4)], ink)
		"stone":
			on.draw_rect(Rect2(at - Vector2(r, r) * 0.45, Vector2(r, r) * 0.9), ink)
		"fuel":
			on.draw_circle(at + Vector2(0, r * 0.2), r * 0.42, ink, true, -1, true)
			on.draw_colored_polygon([at + Vector2(0, -r * 0.75), at + Vector2(r * 0.38, r * 0.05), at + Vector2(-r * 0.38, r * 0.05)], ink)
