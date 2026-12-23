extends "res://screens/screen.gd"
## 01 Main menu

var _left := UI.column([], 11)
var _right: Control
var _info := UI.column([], 8)
var _globe: Control


func _ready() -> void:
	_globe = add_globe("", 0.53, 0.53, 0.88)
	_left.custom_minimum_size.x = 350
	put(_left, PRESET_CENTER_LEFT, 60, -300, 410, 300)
	_right = UI.panel(_info)
	put(_right, PRESET_TOP_RIGHT, -360, 90, -50, 90)
	_right.visible = false
	fill()


func fill() -> void:
	UI.clear(_left)
	for part in ["Develop", "of the Planet"]:
		_left.add_child(UI.label(part, "Title"))
	_left.add_child(UI.label("Build a country together with other players.", "Muted"))
	_left.add_child(Control.new())
	var first: Button
	if app.countries:
		first = UI.button("Continue: " + app.countries[0].name, app.resume, "Primary")
	elif app.api.token:
		first = UI.button("Choose a country", app.go.bind("planets"), "Primary")
	else:
		first = UI.button("Sign in or register", app.go.bind("login"), "Primary")
	first.name = "Start"
	_left.add_child(first)
	if app.countries or not app.api.token:
		_left.add_child(UI.button("Look at the planet", app.go.bind("planets")))
	if app.api.token:
		var learn := UI.button("Practice planet", app.go.bind("practice"))
		learn.name = "Practice"
		_left.add_child(learn)
	_left.add_child(UI.button("Settings", app.go.bind("settings")))
	if app.api.token:
		_left.add_child(UI.button("Sign out", app.sign_out))
		if app.player:
			_left.add_child(UI.label("Signed in as " + app.player.name, "Muted"))
	_left.add_child(UI.button("Exit", func(): get_tree().quit()))
	first.grab_focus()
	if await app.load_planets() != "" or app.planets.is_empty() or not is_inside_tree():
		return
	var planet: Dictionary = app.planets[0]
	UI.clear(_info)
	_info.add_child(UI.label(planet.name, "Heading"))
	_info.add_child(HSeparator.new())
	_info.add_child(UI.pair("Planet time", planet_age(planet)))
	_info.add_child(UI.pair("Countries led by players", "%d of %d" % [planet.claimed, planet.slots]))
	_info.add_child(UI.pair("Led by a computer", UI.number(planet.computer)))
	_info.add_child(UI.pair("Free countries", "%d" % planet.free))
	_right.visible = true
	if await app.load_map(planet.id) == "" and is_inside_tree():
		_globe.set_surface(app.globes[planet.id])
