extends "res://screens/screen.gd"
## 02 Sign in, register, choose a new password, and confirm the email address

const Logo := preload("res://view/logo.gd")
const WORDS := {  # title, line below it, button, hint
	"in": ["Welcome back", "Your country waits for its president", "SIGN IN", ""],
	"new": ["New president", "One account for every planet", "CREATE ACCOUNT", "Use at least 10 characters for the password."],
	"digits": ["Second step", "This account belongs to an administrator", "SIGN IN", "Enter the six digits that your authenticator app shows now."],
	"forgot": ["Forgot your password?", "We send a code to your email address", "SEND THE CODE", "You can also use a code that the person who runs the server gave you."],
	"reset": ["A new password", "Every other session will end", "SAVE THE PASSWORD", "The code works for one hour. Use at least 10 characters for the password."],
	"confirm": ["Check your email", "", "CONFIRM", "The code works for one hour. Look in the spam folder too."],
}
const SHOWS := {
	"in": ["email", "password", "ticks"], "new": ["name", "email", "password", "ticks"], "digits": ["code"],
	"forgot": ["email"], "reset": ["email", "code", "password", "ticks"], "confirm": ["code"],
}
var mode := ""
var _email := LineEdit.new()
var _password := LineEdit.new()
var _name := LineEdit.new()
var _code := LineEdit.new()
var _invitation := LineEdit.new()
var _keep := CheckBox.new()
var _error := UI.label("", "Error", true)
var _go: Button
var _tabs: Array[Button] = []
var _parts := {}
var _code_title := UI.label("", "Section")
var _forgot := UI.button("Forgot your password?", _mode.bind("forgot"), "Quiet")
var _have_code := UI.button("I already have a code", _mode.bind("reset"), "Quiet")
var _again := UI.button("Send another code", _send_again, "Quiet")
var _title := UI.label("", "Heading")
var _about := UI.label("", "Muted")
var _hint := UI.label("", "Muted", true)


func _ready() -> void:
	var planet: String = app.planets[0].id if app.planets else ""
	add_globe(planet, 0.58, 0.55, 1.0)
	put(Logo.new(), PRESET_TOP_LEFT, 40, 40, 440, 212)
	_tabs = [with_icon(UI.button("Sign in", _mode.bind("in"), "Tab"), "key", 18), with_icon(UI.button("Register", _mode.bind("new"), "Tab"), "user", 18)]
	for tab in _tabs:
		UI.grow(tab).alignment = HORIZONTAL_ALIGNMENT_CENTER
	_email.placeholder_text = "you@example.com"
	_password.secret = true
	_name.placeholder_text = "Shown to other players"
	_invitation.placeholder_text = "XXXX-XXXX-XXXX"
	_keep.text = "Keep me signed in on this computer"
	_keep.button_pressed = true
	var show := CheckBox.new()
	show.text = "Show password"
	show.toggled.connect(func(on): _password.secret = not on)
	_go = UI.button("Sign in", _submit, "Primary")
	_go.name = "Go"
	_forgot.name = "Forgot"
	_have_code.name = "HaveCode"
	_again.name = "Again"
	for line in [_email, _password, _name, _code, _invitation]:
		line.text_submitted.connect(func(_t): _submit())
	_parts = {
		"invitation": _part(UI.label("INVITATION CODE", "Section"), "key", _invitation), "name": _part(UI.label("PLAYER NAME", "Section"), "user", _name),
		"email": _part(UI.label("EMAIL", "Section"), "mail", _email), "code": _part(_code_title, "key", _code),
		"password": _part(UI.label("PASSWORD", "Section"), "lock", _password), "ticks": UI.row([show, _keep], 16),
	}
	var form := UI.column([UI.row(_tabs, 8), _title, _about], 9)
	for part in _parts.values() + [_hint, _error, _go, _forgot, _have_code, _again, UI.button("Back to menu", _leave, "Quiet")]:
		form.add_child(part)
	var box := UI.panel(form)
	for l in [_title, _about]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	put(box, PRESET_CENTER, -230, -100, 230, -100)
	box.grow_vertical = GROW_DIRECTION_BOTH
	box.grow_horizontal = GROW_DIRECTION_BOTH
	_mode(args.get("mode", "in"))


static func _part(title: Label, icon: String, line: LineEdit) -> Control:
	return UI.column([title, field(icon, line)], 5)


func _mode(new: String) -> void:
	mode = new
	for part in _parts:
		_parts[part].visible = part in SHOWS[mode] or (part == "invitation" and mode == "new" and app.invite_only)
	_tabs[0].theme_type_variation = "Tab" if mode == "new" else "TabOn"
	_tabs[1].theme_type_variation = "TabOn" if mode == "new" else "Tab"
	for tab in _tabs:
		tab.visible = mode != "confirm"
	_title.text = WORDS[mode][0]
	_about.text = "We sent a code to " + app.player.email if mode == "confirm" else WORDS[mode][1]
	_go.text = WORDS[mode][2]
	_hint.text = WORDS[mode][3]
	_hint.visible = _hint.text != ""
	_code_title.text = "SIX DIGITS" if mode == "digits" else "CODE FROM THE EMAIL"
	_code.placeholder_text = "000000" if mode == "digits" else "XXXX-XXXX"
	_code.text = ""
	_forgot.visible = mode == "in"
	_have_code.visible = mode == "forgot"
	_again.visible = mode == "confirm"
	_error.text = ""
	var first := {"in": _email, "new": _invitation if app.invite_only else _name, "forgot": _email}
	first.get(mode, _code).grab_focus()


## What is missing, in words, or "".
func _missing() -> String:
	var shown: Array = SHOWS[mode]
	if "email" in shown and not _email.text.contains("@"):
		return "Please enter your email address."
	if "code" in shown and not _code.text.strip_edges():
		return "Please enter the code."
	if "password" in shown and not _password.text:
		return "Please enter your password."
	if mode in ["new", "reset"] and _password.text.length() < 10:
		return "The password needs at least 10 characters."
	return ""


func _submit() -> void:
	if _go.disabled:
		return
	_error.text = _missing()
	if _error.text:
		return
	_go.disabled = true
	var problem: String = await _send()
	if is_inside_tree():
		_go.disabled = false
		_error.text = problem


## Do what the button says. Returns what went wrong, or "".
func _send() -> String:
	var asked := mode
	var reply: Dictionary
	match asked:
		"in", "digits":
			reply = await app.api.post("auth/login", {"email": _email.text, "password": _password.text, "digits": _code.text})
		"new":
			reply = await app.api.post("auth/register", {"email": _email.text, "password": _password.text, "name": _name.text, "invitation": _invitation.text})
		"forgot":
			reply = await app.api.post("auth/recover", {"email": _email.text})
		"reset":
			reply = await app.api.post("auth/reset", {"email": _email.text, "code": _code.text, "password": _password.text})
		"confirm":
			reply = await app.api.post("auth/confirm", {"code": _code.text})
	if not is_inside_tree() or mode != asked:
		return ""
	if not reply.ok:
		if reply.code == "SECOND_STEP_REQUIRED" and asked == "in":
			_mode("digits")
			return ""
		return reply.message
	match asked:
		"forgot":
			_mode("reset")
			app.say("If this address has an account, a code is on its way.")
			return ""
		"reset":
			_mode("in")
			app.say("Your new password is saved. Please sign in.")
			return ""
		"in", "digits", "new":
			app.api.remember = _keep.button_pressed and app.persist
			app.api.set_token(reply.data.token)
	var problem: String = await app.load_player()
	if problem == "" and is_inside_tree():
		app.resume()
	return problem


func _send_again() -> void:
	var reply: Dictionary = await app.api.post("auth/confirm/again")
	if is_inside_tree():
		_error.text = reply.message
		if reply.ok:
			app.say("A new code is on its way. Older codes no longer work.")


func _leave() -> void:
	if mode == "confirm":
		app.sign_out()
	else:
		app.go("menu")
