extends Control
## The interactive map: drag to move, wheel or +/- to zoom, click or arrow keys to choose a country.

signal chosen(slot: int)
signal plot_chosen(plot: int)

const UI := preload("res://ui.gd")
const Flag := preload("res://view/flag.gd")
const World := preload("res://view/world.gd")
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
var still := false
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


func _init(map: Dictionary) -> void:
	clip_contents = true
	focus_mode = Control.FOCUS_ALL
	world = World.new(map)
	_center = Vector2(map.width, map.height) / 2
	add_child(world)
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
	focus_entered.connect(_labels.queue_redraw)
	focus_exited.connect(_labels.queue_redraw)


## Show the buildings of `mine`. They can then be clicked.
func set_plots(node: Node2D) -> void:
	plots = node
	world.add_child(plots)


func show_countries(list: Array) -> void:
	charters = list
	_redraw()


func select(slot: int) -> void:
	selected = slot
	_redraw()


func _open() -> Rect2:
	return Rect2(inset.x, inset.y, maxf(100, size.x - inset.x - inset.z), maxf(100, size.y - inset.y - inset.w))


func _least() -> float:
	var free := _open().size
	return minf(free.x / world.data.width, free.y / world.data.height)


func _place() -> void:
	_zoom = clampf(_zoom, _least(), 3.0)
	_center = _center.clamp(Vector2.ZERO, Vector2(world.data.width, world.data.height))
	world.scale = Vector2.ONE * _zoom
	world.position = _open().get_center() - _center * _zoom
	_redraw()


func _redraw() -> void:
	_marks.queue_redraw()
	_labels.queue_redraw()


func _aim(center: Vector2, zoom: float) -> void:
	_aimed = false
	if _move:
		_move.kill()
	_center = center
	_zoom = zoom
	_place()


func _glide(wanted: Callable) -> void:
	_wanted = wanted
	var center: Vector2 = wanted.call()[0]
	var zoom: float = wanted.call()[1]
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
		_zoom = lerpf(from[1], zoom, t)
		_place(), 0.0, 1.0, 0.6)


func show_all() -> void:
	_glide(func(): return [Vector2(world.data.width, world.data.height) / 2, _least()])


## Fill about `share` of the free space with one country.
func focus_on(slot: int, share := 0.6, others: Array = []) -> void:
	var area := Rect2(world.borders[slot][0], Vector2.ZERO)
	for s in [slot] + others:
		for point in world.borders[s]:
			area = area.expand(point)
	_glide(func():
		var free := _open().size * share
		return [area.get_center(), minf(free.x / area.size.x, free.y / area.size.y)])


func zoom_by(factor: float, at := Vector2.INF) -> void:
	if at == Vector2.INF:
		at = _open().get_center()
	var fixed := (at - world.position) / _zoom
	var zoom := clampf(_zoom * factor, _least(), 3.0)
	_aim(fixed - (at - _open().get_center()) / zoom, zoom)


func slot_at(place: Vector2) -> int:
	var p := (place - world.position) / _zoom
	for slot in world.borders.size():
		if Geometry2D.is_point_in_polygon(p, world.borders[slot]):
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
				grab_focus(true)
			else:
				if not _dragged and _press != Vector2.INF:
					var plot := plot_at(event.position)
					var slot := slot_at(event.position)
					if plot >= 0:
						plot_chosen.emit(plot)
					elif slot >= 0:
						chosen.emit(slot)
				_press = Vector2.INF
			accept_event()
		elif event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			zoom_by(1.18 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1 / 1.18, event.position)
			accept_event()
	elif event is InputEventMouseMotion:
		if _press != Vector2.INF:
			if event.position.distance_to(_press) > 5:
				_dragged = true
			if _dragged:
				_aim(_center - event.relative / _zoom, _zoom)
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
	for c in charters:
		if c.claimed:
			var tint := Color(c.country.flag.colors[0])
			tint.a = 0.25 if c.country.computer else 0.42
			_marks.draw_colored_polygon(world.borders[c.slot].slice(0, -1), tint)
	for ring in world.borders:
		_marks.draw_polyline(ring, Color(0.02, 0.05, 0.08, 0.75), 2.2 * px, true)
	for r in routes:
		_draw_route(r, px)
	if hovered >= 0 and hovered != selected:
		_marks.draw_polyline(world.borders[hovered], Color(1, 1, 1, 0.8), 2.0 * px, true)
	if mine >= 0:
		_marks.draw_polyline(world.borders[mine], UI.GOLD, 4.0 * px, true)
	if selected >= 0:
		_marks.draw_colored_polygon(world.borders[selected].slice(0, -1), Color(UI.TEAL, 0.13))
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
	for c in charters:
		var at := screen_center(c.slot)
		if not Rect2(Vector2.ZERO, size).grow(80).has_point(at):
			continue
		if c.slot == mine and plots and _zoom > 0.7:
			continue  # the top bar names this country, and its buildings need the space
		var big: bool = c.slot in [selected, mine]
		var text: String = c.country.name if c.claimed else c.land_name
		var points := 19 if big else 15
		var high := 0.0
		if c.claimed:
			var w := 34.0 if big else 27.0
			Flag.paint(_labels, Rect2(at + Vector2(-w / 2, -w * 0.62 - 9), Vector2(w, w * 0.62)), c.country.flag)
			high = 6.0
		var spot := at + Vector2(-110, high + points * 0.4)
		_labels.draw_string_outline(font, spot, text, HORIZONTAL_ALIGNMENT_CENTER, 220, points, 5, Color(0.02, 0.05, 0.08, 0.9))
		_labels.draw_string(font, spot, text, HORIZONTAL_ALIGNMENT_CENTER, 220, points, UI.TEXT if c.claimed or big else Color("e9e2c8"))
		if c.claimed and c.country.computer:
			_labels.draw_string_outline(font, spot + Vector2(0, 14), "Computer", HORIZONTAL_ALIGNMENT_CENTER, 220, 12, 4, Color(0.02, 0.05, 0.08, 0.9))
			_labels.draw_string(font, spot + Vector2(0, 14), "Computer", HORIZONTAL_ALIGNMENT_CENTER, 220, 12, Color("c9d3df"))
		if resources and (_zoom > 0.42 or c.slot == selected):
			var places: Dictionary = world.data.regions[c.slot].deposit_places
			for kind in places:
				mark(_labels, kind, world.position + Vector2(places[kind][0], places[kind][1]) * _zoom, 11.0)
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
