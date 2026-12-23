extends Control
## 17 Production chains: who supplies whom. A line is red when the good has run out and amber when it soon will.

signal opened(type: String)

const UI := preload("res://ui.gd")
const Building := preload("res://view/building.gd")
const PLACES := {
	"iron_mine": Vector2i(0, 0), "fuel_works": Vector2i(0, 1), "timber_mill": Vector2i(0, 2), "quarry": Vector2i(0, 3), "farm": Vector2i(0, 4),
	"steel_mill": Vector2i(1, 0), "medicine_lab": Vector2i(1, 1), "consumer_workshop": Vector2i(1, 2), "cement_mill": Vector2i(1, 3),
	"machine_factory": Vector2i(2, 0), "clinic": Vector2i(2, 1), "people": Vector2i(2, 2)}
const LINKS := [["iron_mine", "iron_ore", "steel_mill"], ["fuel_works", "fuel", "steel_mill"], ["fuel_works", "fuel", "medicine_lab"],
	["timber_mill", "timber", "medicine_lab"], ["timber_mill", "timber", "consumer_workshop"], ["fuel_works", "fuel", "consumer_workshop"],
	["fuel_works", "fuel", "cement_mill"], ["quarry", "stone", "cement_mill"], ["steel_mill", "steel", "machine_factory"],
	["medicine_lab", "medicine", "clinic"], ["consumer_workshop", "consumer_goods", "people"], ["farm", "food", "people"]]
const WORDS := {"iron_ore": "iron ore", "consumer_goods": "goods"}
const NODE := Vector2(248, 82)
const ROW := 100.0
var state: Dictionary
var _boxes := {}


func _init(now: Dictionary) -> void:
	state = now
	custom_minimum_size = Vector2(840, ROW * 5)
	var built := {}
	for b in state.buildings:
		built[b.type] = b
	for type in PLACES:
		var box := _node(type, built.get(type, {}))
		_boxes[type] = box
		add_child(box)
	resized.connect(_arrange)


func _arrange() -> void:
	for type in _boxes:
		var gap := (size.x - NODE.x * 3) / 2
		_boxes[type].position = Vector2(PLACES[type].x * (NODE.x + gap), PLACES[type].y * ROW)
		_boxes[type].size = NODE
	queue_redraw()


func _node(type: String, b: Dictionary) -> Control:
	var name := UI.words(type)
	var about := "Not built"
	var color := UI.MUTED
	if type == "people":
		name = "Households"
		about = "%s people" % UI.number(state.people.population)
	elif b:
		name += " × %d" % b.count
		about = "Running at %s%%" % UI.number(b.running_percent)
		color = UI.GOOD if b.running_percent >= 90 else UI.WARN if b.running_percent >= 1 else UI.BAD
		for limit in b.limits:
			about = limit.text
			break
	var text := UI.label(about, "Muted", true)
	text.add_theme_color_override("font_color", color)
	text.add_theme_font_size_override("font_size", 13)
	var inside := UI.row([UI.grow(UI.column([UI.label(name, "Strong"), text], 0))], 8)
	if type != "people":
		inside.add_child(Building.new(type, 0, 52))
		inside.move_child(inside.get_child(1), 0)
	if type == "people":
		return UI.panel(inside, "Card")
	var box := UI.button("", func(): opened.emit(type))
	box.name = "Chain_" + type
	box.clip_contents = true
	for c in inside.find_children("*", "Control", true, false) + [inside]:
		c.mouse_filter = MOUSE_FILTER_IGNORE
	box.add_child(inside)
	inside.set_anchors_and_offsets_preset(PRESET_FULL_RECT, PRESET_MODE_MINSIZE, 6)
	if b.is_empty():
		inside.modulate.a = 0.65
	return box


func _draw() -> void:
	var font := get_theme_default_font()
	var labels := {}
	for n in LINKS.size():
		var from: Control = _boxes[LINKS[n][0]]
		var to: Control = _boxes[LINKS[n][2]]
		var good: Dictionary = state.stock.get(LINKS[n][1], {"have_lots": 0, "days_left": null})
		var color := UI.TEAL
		if good.have_lots <= 0:
			color = UI.BAD
		elif good.days_left != null and good.days_left < 10:
			color = UI.WARN
		var spread := (n % 4 - 1.5) * 9
		var a := from.position + Vector2(NODE.x, NODE.y / 2 + spread)
		var b := to.position + Vector2(0, NODE.y / 2 + spread)
		if LINKS[n][0] == "farm":
			b = to.position + Vector2(NODE.x / 2, NODE.y)
		var bend := lerpf(a.x, b.x, 0.5) + spread * 1.4
		var line := PackedVector2Array([a, Vector2(bend, a.y), Vector2(bend, b.y), b])
		if LINKS[n][0] == "farm":
			line = PackedVector2Array([a, Vector2(b.x, a.y), b])
		draw_polyline(line, Color(color, 0.85), 2.0, true)
		var way := (b - line[-2]).normalized() * 9
		draw_colored_polygon([b, b - way + way.orthogonal() * 0.55, b - way - way.orthogonal() * 0.55], color)
		if not labels.has(LINKS[n][1]):  # name each good once, where it leaves its maker
			labels[LINKS[n][1]] = true
			draw_string_outline(font, a + Vector2(5, -5), WORDS.get(LINKS[n][1], LINKS[n][1]), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, 4, Color("0b1d2e"))
			draw_string(font, a + Vector2(5, -5), WORDS.get(LINKS[n][1], LINKS[n][1]), HORIZONTAL_ALIGNMENT_LEFT, -1, 12, color)
