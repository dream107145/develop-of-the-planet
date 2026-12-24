extends PanelContainer
## The tutorial's task card, and a gold frame around the control to use next.
## The server decides which tasks are done; this only explains them.

const UI := preload("res://ui.gd")
const Icons := preload("res://view/icons.gd")
const TASKS := {
	1: ["See how your country is doing", "Your people need food, water, homes and power every day. The panel below shows what they have and what needs attention. The strip at the top shows your money: the treasury is public, the companies pay for farms and factories."],
	2: ["Build a farm", "More people need more food. Choose the farm, read its price, and build it. The companies pay."],
	3: ["Find out why a workshop stands still", "One of your buildings makes nothing, but its workers are paid. Open Recovery and read what it says about the consumer workshop."],
	4: ["Buy what is missing", "A neighbor sells fuel. Open Trade, choose fuel and buy 10 lots or more. The full price is shown before you agree."],
	5: ["Switch on the autopilot", "On a real planet, time goes on while you sleep. The autopilot buys what runs low, within your limits. Let it suggest rules and switch it on."],
}
var home: Control  # the country screen
var state := {}
var frame := Panel.new()
var _box := UI.column([], 7)
var _target: Control
var _look := 0.0
var _busy := false
var _asked := 0
var _hint := ""


func _init(screen: Control) -> void:
	home = screen
	theme_type_variation = "CardOn"
	add_child(_box)
	frame.mouse_filter = MOUSE_FILTER_IGNORE
	frame.add_theme_stylebox_override("panel", UI.box(Color.TRANSPARENT, UI.GOLD, 3, 7))
	frame.visible = false
	frame.z_index = 5
	visible = false


func renew() -> void:
	_asked += 1
	var ask := _asked
	var reply: Dictionary = await home.app.api.fetch("practice")
	if is_inside_tree() and ask == _asked:
		_take(reply)


func _take(reply: Dictionary) -> void:
	if not reply.ok:
		home.app.say(reply.message)
	elif reply.data.practice == null:
		home.app.go("practice")
	else:
		if state and reply.data.practice.step != state.step:
			_hint = ""
		state = reply.data.practice
		_fill()


func _fill() -> void:
	visible = true
	UI.clear(_box)
	_look = 0.0
	if state.finished:
		home.app.player.practiced = true
		_box.add_child(UI.label("WELL DONE", "Section"))
		_box.add_child(UI.label("You can lead a country", "Strong"))
		_box.add_child(UI.label("You know where to see problems, how to build, how to trade, and how to be away. Stay here to try things out, or start on a real planet.", "", true))
		var go := UI.button("Go to my country" if home.app.countries else "Choose my real country", _leave, "Primary")
		go.name = "Finish"
		_box.add_child(UI.row([UI.grow(go)]))
		_times()
		return
	var task: Array = TASKS[int(state.step)]
	_box.add_child(UI.row([Icons.icon("book", UI.GOLD, 20), UI.grow(UI.label("Presidential briefing: task %d of %d" % [state.step, state.steps], "Section")), _small("Skip practice", _leave, "LeavePractice")]))
	_box.add_child(UI.label(task[0], "Strong"))
	var words := UI.label(_text(task[1]), "", true)
	_box.add_child(words)
	if state.step == 1:
		var read := UI.button("I have seen it", _read, "Primary")
		read.name = "Seen"
		_box.add_child(read)
	elif state.step == 3 and home.section_name == "recovery":
		_box.add_child(UI.label(_hint if _hint else "What is missing in the consumer workshop?", "Warn" if _hint else "Muted", true))
		var answers := UI.row([], 8)
		for word in ["Workers", "Fuel", "Timber"]:
			var b := UI.button(word, _answer.bind(word))
			b.name = "Answer" + word
			answers.add_child(UI.grow(b))
		_box.add_child(answers)
	_times()


## What to do now, if the main action of this task is already done.
func _text(usual: String) -> String:
	if state.step == 2 and state.building:
		return "The builders are at work. A farm takes four hours. On a real planet these are real hours; here you can let them pass."
	if state.step == 4 and state.on_the_way:
		return "The fuel is on its way. Let an hour pass, and it will arrive."
	return usual


func _times() -> void:
	var row := UI.row([UI.grow(UI.label("Let time pass", "Muted"))], 8)
	for n in [1, 4, 24]:
		row.add_child(_small("1 hour" if n == 1 else "%d hours" % n if n < 24 else "1 day", advance.bind(n), "Pass%d" % n, "Button"))
	_box.add_child(row)


func _small(text: String, action: Callable, id: String, kind := "Quiet") -> Button:
	var b := UI.button(text, action, kind)
	b.name = id
	return b


## The section on the screen changed; the card may need other words.
func moved() -> void:
	if state:
		_fill()


func _send(path: String, body: Variant) -> void:
	if _busy:
		return
	_busy = true
	_asked += 1  # an older answer still on its way no longer counts
	var reply: Dictionary = await home.app.api.post(path, body)
	_busy = false
	if is_inside_tree():
		_take(reply)


func _read() -> void:
	await _send("practice/read", {"step": int(state.step)})


func _answer(word: String) -> void:
	if word == "Fuel":
		await _read()
	else:
		_hint = "%s: there is enough of that. Read the line about the consumer workshop again." % word
		_fill()


func advance(hours: int) -> void:
	await _send("practice/advance", {"hours": hours})
	if is_inside_tree():
		home.refresh()


func _leave() -> void:
	if _busy:
		return
	_busy = true
	var reply: Dictionary = await home.app.api.send(HTTPClient.METHOD_DELETE, "practice")
	_busy = false
	if not is_inside_tree():
		return
	if not reply.ok:
		home.app.say(reply.message)
		return
	home.app.leading = {}
	home.app.no_practice = true
	home.app.resume()


## Names of the controls to use now: the first one that is on the screen gets the frame.
func _next() -> Array:
	var open: RefCounted = home.section
	match int(state.step):
		1:
			return ["Seen"]
		2:
			if state.building:
				return ["Pass4"]
			if home.section_name != "build":
				return ["Nav_Build"]
			return ["Confirm"] if open.chosen == "farm" else ["Pick_farm", "Back", "Catalog"]
		3:
			return ["AnswerFuel"] if _hint else [] if home.section_name == "recovery" else ["Nav_Recovery"]
		4:
			if state.on_the_way:
				return ["Pass1"]
			if home.section_name != "trade":
				return ["Nav_Trade"]
			return ["ConfirmOrder", "Market"] if open.good == "fuel" else ["Trade_fuel", "AllGoods", "Market"]
		5:
			return ["AutopilotOn", "Suggest"] if home.section_name == "autopilot" and not open.draft.is_empty() and open.draft.rules else ["Suggest", "Nav_Autopilot"]
	return ["Finish"]


func _process(delta: float) -> void:
	if state.is_empty():
		return
	_look -= delta
	if _look <= 0 or not is_instance_valid(_target) or not _target.is_visible_in_tree():
		_look = 0.25
		var before := _target if is_instance_valid(_target) else null
		_target = null
		for id in _next() if home._side.visible else ["Nav_Overview"]:  # this card is on the panel
			var found := home.find_child(id, true, false) as Control
			if found and found.is_visible_in_tree():
				_target = found
				break
		if _target and _target != before:
			_reveal(_target)
	frame.visible = _target != null
	if _target:
		var r := _target.get_global_rect().grow(4)
		frame.global_position = r.position
		frame.size = r.size
		frame.modulate.a = 1.0 if home.app.reduced_motion else 0.7 + 0.3 * sin(Time.get_ticks_msec() / 250.0)


## Scroll until the control can be seen.
func _reveal(c: Control) -> void:
	var up := c.get_parent()
	while up and up != home:
		if up is ScrollContainer:
			await get_tree().process_frame
			if is_instance_valid(c) and is_instance_valid(up) and up.is_ancestor_of(c):
				up.ensure_control_visible(c)
			return
		up = up.get_parent()
