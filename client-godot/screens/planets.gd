extends "res://screens/screen.gd"
## 03 Planet selection

var _card := UI.column([], 8)
var _box: Control
var _globe: Control


func _ready() -> void:
	_globe = add_globe("", 0.5, 0.36, 0.60)
	var orbit := Control.new()
	orbit.mouse_filter = MOUSE_FILTER_IGNORE
	put(orbit, PRESET_FULL_RECT)
	orbit.draw.connect(func():
		var middle := Vector2(size.x * 0.5, size.y * 0.36)
		orbit.draw_arc(middle, size.y * 0.325, 0, TAU, 96, Color(UI.TEAL, 0.8), 2, true)
		orbit.draw_set_transform(middle, -0.14, Vector2(1, 0.24))
		orbit.draw_arc(Vector2.ZERO, size.y * 0.5, 0.15, PI - 0.15, 96, Color(UI.TEAL, 0.7), 3, true))
	orbit.resized.connect(orbit.queue_redraw)
	var back := with_icon(UI.button("Back to menu", app.go.bind("menu")), "back", 14)
	var words := UI.column([UI.label("Select planet", "Title"), UI.label("Every planet is a separate world with its own countries", "Kicker")], 0)
	put(UI.row([back, words], 26), PRESET_TOP_LEFT, 34, 30, 760, 100)
	back.size_flags_vertical = SIZE_SHRINK_CENTER
	_box = UI.panel(_card)
	put(_box, PRESET_CENTER_BOTTOM, -330, -30, 330, -30)
	_box.grow_vertical = GROW_DIRECTION_BEGIN
	_card.add_child(UI.label("Loading…", "Muted"))
	fill()


func fill() -> void:
	var problem: String = await app.load_planets()
	if not is_inside_tree():
		return
	if problem or app.planets.is_empty():
		UI.clear(_card)
		_card.add_child(UI.label(problem if problem else "There are no planets yet.", "Error", true))
		_card.add_child(UI.button("Try again", fill, "Primary"))
		return
	_show(0)


func _show(index: int) -> void:
	var planet: Dictionary = app.planets[index]
	UI.clear(_card)
	if app.planets.size() > 1:
		var names := UI.row([], 8)
		for n in app.planets.size():
			names.add_child(UI.grow(UI.button(app.planets[n].name, _show.bind(n), "Chosen" if n == index else "Button")))
		_card.add_child(names)
	var name := UI.label(planet.name, "Heading")
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name.add_theme_color_override("font_color", UI.TEAL)
	_card.add_child(name)
	_card.add_child(HSeparator.new())
	var left := UI.column([UI.pair("Planet time", planet_age(planet)), UI.pair("Speed", "Real time" if planet.speed == 1 else "%d× real time" % planet.speed, "One hour on the planet takes %s, also while you are away." % hour_takes(planet))])
	var right := UI.column([UI.pair("Free countries", "%d of %d" % [planet.free, planet.slots]), UI.pair("Starting package", "Equal for all", "Every new country gets the same money, goods, people and buildings.")])
	_card.add_child(UI.row([UI.grow(left), VSeparator.new(), UI.grow(right)], 20))
	_card.add_child(UI.label("One planet hour takes %s. The planet keeps running while you are away." % hour_takes(planet), "Muted", true))
	var enter := UI.button("Enter " + planet.name, app.go.bind("map", {"planet": planet}), "Primary")
	enter.name = "Enter"
	_card.add_child(enter)
	enter.grab_focus(true)
	var picture: Texture2D = await app.globe(planet.id)
	if is_inside_tree() and picture:
		_globe.set_surface(picture)
	var problem: String = await app.load_map(planet.id)
	if is_inside_tree():
		if problem:
			app.say(problem)
		else:
			_globe.set_surface(app.globes[planet.id])
