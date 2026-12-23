extends "res://screens/screen.gd"
## 02 Sign in and register

var _new := false
var _email := LineEdit.new()
var _password := LineEdit.new()
var _name := LineEdit.new()
var _keep := CheckBox.new()
var _error := UI.label("", "Error", true)
var _go: Button
var _tabs: Array[Button] = []
var _name_part: Control
var _hint := UI.label("", "Muted", true)


func _ready() -> void:
	var planet: String = app.planets[0].id if app.planets else ""
	add_globe(planet, 0.5, 0.62, 1.15)
	_tabs = [UI.button("Sign in", _mode.bind(false)), UI.button("Register", _mode.bind(true))]
	for tab in _tabs:
		UI.grow(tab)
	_email.placeholder_text = "you@example.com"
	_password.secret = true
	_name.placeholder_text = "Shown to other players"
	_keep.text = "Keep me signed in on this computer"
	_keep.button_pressed = true
	var show := CheckBox.new()
	show.text = "Show password"
	show.toggled.connect(func(on): _password.secret = not on)
	_go = UI.button("Sign in", _submit, "Primary")
	_go.name = "Go"
	_name_part = UI.column([UI.label("PLAYER NAME", "Section"), _name], 5)
	for field in [_email, _password, _name]:
		field.text_submitted.connect(func(_t): _submit())
	var form := UI.column([
		UI.row(_tabs, 8), _name_part, UI.label("EMAIL", "Section"), _email, UI.label("PASSWORD", "Section"), _password,
		UI.row([show, _keep], 16), _hint, _error, _go, UI.button("Back to menu", app.go.bind("menu"), "Quiet")], 9)
	var box := UI.panel(form)
	put(box, PRESET_CENTER, -230, -250, 230, 250)
	box.grow_vertical = GROW_DIRECTION_BOTH
	box.grow_horizontal = GROW_DIRECTION_BOTH
	_mode(false)


func _mode(new: bool) -> void:
	_new = new
	_name_part.visible = new
	_tabs[0].theme_type_variation = "Button" if new else "Chosen"
	_tabs[1].theme_type_variation = "Chosen" if new else "Button"
	_go.text = "Create account" if new else "Sign in"
	_hint.text = "Use at least 10 characters for the password." if new else "Passwords cannot be recovered yet, so keep yours safe."
	_error.text = ""
	(_name if new else _email).grab_focus()


func _submit() -> void:
	if _go.disabled:
		return
	if _new and _password.text.length() < 10:
		_error.text = "The password needs at least 10 characters."
		return
	if not _email.text.contains("@") or not _password.text:
		_error.text = "Please enter your email address and password."
		return
	_go.disabled = true
	_error.text = ""
	var body := {"email": _email.text, "password": _password.text}
	if _new:
		body["name"] = _name.text
	var reply: Dictionary = await app.api.post("auth/register" if _new else "auth/login", body)
	var problem: String = reply.message
	if reply.ok:
		app.api.remember = _keep.button_pressed and app.persist
		app.api.set_token(reply.data.token)
		problem = await app.load_player()
	if not is_inside_tree():
		return
	_go.disabled = false
	if problem:
		_error.text = problem
	else:
		app.resume()
