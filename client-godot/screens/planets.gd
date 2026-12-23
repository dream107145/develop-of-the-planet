extends "res://screens/screen.gd"
## 03 Planet selection

var _card := UI.column([], 8)
var _box: Control
var _globe: Control


func _ready() -> void:
	_globe = add_globe("", 0.5, 0.36, 0.60)
	var head := UI.column([UI.label("Select a planet", "Title"), UI.label("Every planet is a separate world with its own countries.", "Muted")], 2)
	put(head, PRESET_TOP_LEFT, 60, 40, 700, 120)
	put(UI.button("Back to menu", app.go.bind("menu")), PRESET_TOP_RIGHT, -200, 44, -50, 88)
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
	_card.add_child(UI.label(planet.name, "Heading"))
	var left := UI.column([UI.pair("Planet time", planet_age(planet)), UI.pair("Speed", "Real time", "One hour on the planet takes one real hour, also while you are away.")])
	var right := UI.column([UI.pair("Free countries", "%d of %d" % [planet.free, planet.slots]), UI.pair("Starting package", "Equal for all", "Every new country gets the same money, goods, people and buildings.")])
	_card.add_child(UI.row([UI.grow(left), VSeparator.new(), UI.grow(right)], 20))
	_card.add_child(UI.label("The planet keeps running at real speed while you are away. Nobody can pause it.", "Muted", true))
	var enter := UI.button("Enter " + planet.name, app.go.bind("map", {"planet": planet}), "Primary")
	enter.name = "Enter"
	_card.add_child(enter)
	enter.grab_focus()
	var problem: String = await app.load_map(planet.id)
	if is_inside_tree():
		if problem:
			app.say(problem)
		else:
			_globe.set_surface(app.globes[planet.id])
