extends "res://screens/screen.gd"
## 01 Main menu

const Logo := preload("res://view/logo.gd")
const TopBar := preload("res://view/top_bar.gd")
var _left := UI.column([], 9)
var _right := UI.column([], 14)
var _top: Control
var _globe: Control
var _asked := 0


func _ready() -> void:
	_globe = add_globe(app.globes.keys()[0] if app.globes else "", 0.56, 0.55, 0.92)
	put(Logo.new(), PRESET_TOP_LEFT, 56, 76, 456, 248)
	put(_left, PRESET_TOP_LEFT, 56, 270, 406, 270)
	put(_right, PRESET_TOP_RIGHT, -330, 84, -20, 84)
	fill()


func _item(icon: String, text: String, action: Callable, kind := "Button") -> Button:
	var b := UI.button(text, action, kind)
	b.text = text
	_left.add_child(b)  # it knows its theme only from here on
	b.icon = Icons.texture(icon, 24)
	b.add_theme_constant_override("icon_max_width", 24)
	b.add_theme_constant_override("h_separation", 34)
	b.add_theme_font_size_override("font_size", 19)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	b.custom_minimum_size.y = 54 if kind == "Primary" else 46
	for state in ["normal", "hover", "pressed", "focus"]:
		var look: StyleBox = b.get_theme_stylebox(state, kind).duplicate()
		look.content_margin_left = 24
		b.add_theme_stylebox_override(state, look)
	return b


func fill() -> void:
	UI.clear(_left)
	var first: Button
	if app.countries:
		first = _item("play", "Continue: " + app.countries[0].name, app.resume, "Primary")
	elif app.player and not app.player.confirmed:
		first = _item("mail", "Confirm your email address", app.resume, "Primary")
	elif app.player and app.player.suspended:
		first = _item("policies", "Your account is suspended", app.resume, "Primary")
	elif app.api.token:
		first = _item("play", "Choose a country", app.go.bind("planets"), "Primary")
	else:
		first = _item("user", "Sign in or register", app.go.bind("login"), "Primary")
	first.name = "Start"
	for n in range(1, app.countries.size()):  # on other planets
		_item("play", "Continue: " + app.countries[n].name, app.go.bind("overview", {"country": app.countries[n]})).name = "Start%d" % (n + 1)
	if app.countries or not app.api.token:
		_item("globe", "Look at the planet", app.go.bind("planets"))
	if app.player and app.player.decisions and not app.player.suspended:
		_item("policies", "Decisions about you", app.go.bind("decisions")).name = "Decisions"
	if app.api.token and app.player.get("confirmed", true) and not app.player.get("suspended"):
		_item("book", "Practice planet", app.go.bind("practice")).name = "Practice"
	if app.countries:
		_item("rankings", "Rankings", app.go.bind("overview", {"country": app.countries[0], "section": "rankings"})).name = "Rankings"
	_item("gear", "Settings", app.go.bind("settings"))
	_item("question", "About", func():
		app.say("Develop of the Planet: lead a country on a planet whose time never stops, together with other players. This is an early version, still being built."))
	if app.api.token:
		_item("key", "Sign out", app.sign_out)
	_item("exit", "Exit", func(): get_tree().quit())
	if app.player:
		_left.add_child(UI.label("Signed in as " + app.player.name, "Muted"))
	var motto := UI.label("Build. Trade. Prosper.", "Motto")
	motto.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	motto.custom_minimum_size.y = 44
	motto.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_left.add_child(motto)
	first.grab_focus(true)
	if app.countries:
		_show_top()
	elif _top:
		_top.queue_free()
		_top = null
	_asked += 1
	var mine := _asked  # the menu is filled again when the player or the server's answer changes
	if await app.load_planets() != "" or app.planets.is_empty() or not is_inside_tree() or mine != _asked:
		return
	var planet: Dictionary = app.planets[0]
	var picture: Texture2D = await app.globe(planet.id)
	if not is_inside_tree() or mine != _asked:
		return
	_globe.set_surface(picture)
	var board: Dictionary = await app.api.fetch("planets/%s/rankings" % planet.id)
	if not is_inside_tree() or mine != _asked:
		return
	var groups: Array = board.data.divisions if board.ok else []
	_cards(planet, groups, picture)
	# The land is made ready now, so that the country opens quickly.
	if await app.load_map(planet.id) == "" and is_inside_tree() and mine == _asked and app.globes[planet.id] != picture:
		_globe.set_surface(app.globes[planet.id])
		_cards(planet, groups, app.globes[planet.id])


func _cards(planet: Dictionary, groups: Array, picture: Texture2D) -> void:
	UI.clear(_right)
	var small := Globe.new()
	small.still = true
	small.set_surface(picture)
	small.custom_minimum_size = Vector2(64, 64)
	_right.add_child(UI.panel(UI.column([UI.row([small, UI.label(planet.name, "Heading")], 14), HSeparator.new(), UI.pair("Planet time", planet_age(planet)),
		UI.pair("Led by players", "%d of %d" % [planet.claimed, planet.slots]), UI.pair("Led by a computer", UI.number(planet.computer)), UI.pair("Free countries", "%d" % planet.free)], 7)))
	var all := []
	for g in groups:
		all.append_array(g.countries.filter(func(c): return c.values.overall != null))
	all.sort_custom(func(a, b): return a.values.overall > b.values.overall)
	var list := UI.column([UI.row([Icons.icon("rankings", UI.GOLD, 28), UI.label("Top countries", "Heading")], 12), HSeparator.new()], 7)
	for n in mini(5, all.size()):
		list.add_child(UI.row([UI.label(str(n + 1), "Strong"), Flag.new(all[n].flag, 32), UI.grow(UI.label(all[n].name)), UI.label(UI.number(all[n].values.overall, 1), "Strong")], 14))
	if all.is_empty():
		list.add_child(UI.label("The first scores appear after one whole day.", "Muted", true))
	_right.add_child(UI.panel(list))


## The numbers of the player's country, as on the country screen.
func _show_top() -> void:
	var reply: Dictionary = await app.api.fetch("countries/%s/dashboard" % app.countries[0].id)
	if not reply.ok or not is_inside_tree() or not app.countries:
		return
	if _top:
		_top.queue_free()
	_top = TopBar.new()
	put(_top, PRESET_TOP_WIDE, 0, 0, 0, TopBar.HIGH)
	_top.fill(reply.data, reply.data.money_minor, int(reply.data.country.stage))
	_top.country.pressed.connect(app.resume)
	_top.country.name = "TopCountry"
