extends "res://screens/screen.gd"
## The door to the tutorial: start it, go on with it, or go straight to a real planet.

var _card := UI.column([], 11)


func _ready() -> void:
	add_globe(app.planets[0].id if app.planets else "", 0.5, 0.62, 1.15)
	var box := UI.panel(_card)
	put(box, PRESET_CENTER, -290, -170, 290, 170)
	box.grow_vertical = GROW_DIRECTION_BOTH
	_card.add_child(UI.label("Loading…", "Muted"))
	var reply: Dictionary = await app.api.fetch("practice")
	if not is_inside_tree():
		return
	if not reply.ok:
		app.go("menu")
		app.say(reply.message)
		return
	_show(reply.data.practice)


func _show(state: Variant) -> void:
	UI.clear(_card)
	_card.add_child(UI.row([Icons.icon("book", UI.GOLD, 36), UI.column([UI.label("Presidential briefing", "Kicker"), UI.label("Practice first?", "Title")], 2)], 14))
	_card.add_child(HSeparator.new())
	_card.add_child(UI.label("Learn to lead a country on a small planet of your own. Five short tasks take about ten minutes: read your country's needs, build a farm, find out why a workshop stands still, buy what it needs, and switch on the autopilot.", "", true))
	_card.add_child(UI.label("Nothing there counts. Time passes when you say so, computers lead your neighbors, and the planet is deleted when you leave it.", "Muted", true))
	var first: Button
	if state != null:
		first = _button("Go on with task %d of %d" % [mini(int(state.step), int(state.steps)), state.steps], _open.bind(state), "GoOn", "Primary")
		_button("Start again from the beginning", _start, "StartPractice")
	else:
		first = _button("Start practice", _start, "StartPractice", "Primary")
	if app.countries:
		_button("Back to menu", app.go.bind("menu"), "SkipPractice", "Quiet")
	else:
		_button("Skip, and choose my real country", func():
			app.no_practice = true
			app.go("planets"), "SkipPractice")
	first.grab_focus(true)


func _button(text: String, action: Callable, id: String, kind := "Button") -> Button:
	var b := UI.button(text, action, kind)
	b.name = id
	_card.add_child(b)
	return b


func _start() -> void:
	UI.clear(_card)
	_card.add_child(UI.label("Preparing your practice planet…", "Muted"))
	var reply: Dictionary = await app.api.post("practice")
	if not is_inside_tree():
		return
	if reply.ok:
		_open(reply.data.practice)
	else:
		app.go("menu")
		app.say(reply.message)


func _open(state: Dictionary) -> void:
	app.go("overview", {"country": state.country})
