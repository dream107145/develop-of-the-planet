extends "res://screens/screen.gd"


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
		UI.label("SERVER ADDRESS", "Section"), field("globe", address), error, UI.button("Save and go back", back, "Primary")], 12))
	add_globe(app.planets[0].id if app.planets else "", 0.5, 0.55, 1.0)
	put(box, PRESET_CENTER, -250, 0, 250, 0)
	box.grow_vertical = GROW_DIRECTION_BOTH
