extends "res://screens/screen.gd"
## Display, connection and, when signed in, the player's own data

var _account := UI.column([], 8)


func _ready() -> void:
	var address := LineEdit.new()
	address.text = app.api.server
	var error := UI.label("", "Error", true)
	var sizes := UI.row([], 8)
	for value in [1.0, 1.15, 1.3]:
		sizes.add_child(UI.grow(UI.button("%d%%" % roundi(value * 100), func():
			app.text_size = value
			app.save_settings()
			app.go("settings"), "Chosen" if is_equal_approx(value, app.text_size) else "Button")))
	var motion := CheckBox.new()
	motion.text = "Reduce motion"
	motion.button_pressed = app.reduced_motion
	motion.toggled.connect(func(on):
		app.reduced_motion = on
		app.save_settings())
	var full := CheckBox.new()
	full.text = "Full screen"
	full.button_pressed = get_window().mode == Window.MODE_FULLSCREEN
	full.toggled.connect(func(on):
		get_window().mode = Window.MODE_FULLSCREEN if on else Window.MODE_WINDOWED
		app.save_settings())
	var back := func():
		var wanted := address.text.strip_edges().trim_suffix("/")
		if not app.api.safe(wanted):
			error.text = "Use an https address. Only this computer (127.0.0.1) may use http."
			return
		if wanted != app.api.server:
			app.api.set_token("")  # a session belongs to one server
			app.forget_player()
			app.planets = []
			app.api.server = wanted
		app.save_settings()
		app.go("menu")
	var box := UI.panel(UI.column([UI.row([Icons.icon("gear", UI.GOLD, 34), UI.column([UI.label("Display and connection", "Kicker"), UI.label("System settings", "Heading")], -2)], 12), HSeparator.new(), UI.label("TEXT SIZE", "Section"), sizes, motion, full,
		UI.label("SERVER ADDRESS", "Section"), field("globe", address), error, _account, UI.button("Save and go back", back, "Primary")], 12))
	add_globe(app.planets[0].id if app.planets else "", 0.5, 0.55, 1.0)
	put(box, PRESET_CENTER, -250, 0, 250, 0)
	box.grow_vertical = GROW_DIRECTION_BOTH
	_show_account()


func _show_account() -> void:
	UI.clear(_account)
	if not app.player:
		return
	_account.add_child(UI.label("YOUR ACCOUNT", "Section"))
	var save := UI.button("Save a copy of my data", _save_data)
	save.name = "SaveData"
	var delete := UI.button("Delete my account", _ask_delete)
	delete.name = "DeleteAccount"
	_account.add_child(UI.row([UI.grow(save), UI.grow(delete)], 8))


## Everything the server stores about this player, as a file in the documents folder.
func _save_data() -> void:
	var reply: Dictionary = await app.api.fetch("me/data")
	if not is_inside_tree():
		return
	if not reply.ok:
		app.say(reply.message)
		return
	var path: String = app.documents.path_join("develop-of-the-planet-my-data.json")
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file:
		file.store_string(JSON.stringify(reply.data, "\t"))
	app.say("Saved as " + path if file else "The file could not be written to " + app.documents)


func _ask_delete() -> void:
	UI.clear(_account)
	_account.add_child(UI.label("DELETE MY ACCOUNT", "Section"))
	_account.add_child(UI.label("Your email address, name, password and sign-ins are removed for good. Your country stays on the planet without a president's name, and nobody can lead it again.", "Muted", true))
	var password := LineEdit.new()
	password.secret = true
	password.placeholder_text = "Your password"
	_account.add_child(field("lock", password))
	var problem := UI.label("", "Error", true)
	_account.add_child(problem)
	var sure := UI.button("Delete it for good", func():
		var reply: Dictionary = await app.api.post("me/delete", {"password": password.text})
		if not is_inside_tree():
			return
		if not reply.ok:
			problem.text = reply.message
			return
		app.api.set_token("")
		app.forget_player()
		app.go("menu")
		app.say("Your account has been deleted."))
	sure.name = "DeleteForGood"
	_account.add_child(UI.row([UI.grow(sure), UI.grow(UI.button("Keep my account", _show_account))], 8))
	password.grab_focus()
