extends "res://screens/screen.gd"
## Decisions about this player: what changed, why, and the way to object. Also open while suspended.

var _list := UI.column([], 12)


func _ready() -> void:
	add_globe(app.planets[0].id if app.planets else "", 0.5, 0.55, 1.0)
	var title := UI.row([Icons.icon("policies", UI.GOLD, 34), UI.column([UI.label("Decisions about your account", "Kicker"), UI.label("What was decided", "Heading")], -2)], 12)
	var scroll := UI.scroll(_list)
	scroll.custom_minimum_size.y = 470
	var back := UI.button("Back to menu", app.go.bind("menu"), "Quiet")
	put(UI.panel(UI.column([title, HSeparator.new(), scroll, back], 12)), PRESET_CENTER, -340, -330, 340, 300)
	refresh()


func refresh() -> void:
	var reply: Dictionary = await app.api.fetch("me/decisions")
	if not is_inside_tree():
		return
	if reply.ok:
		_fill(reply.data.decisions)
	else:
		app.say(reply.message)


func _fill(decisions: Array) -> void:
	UI.clear(_list)
	if app.player.get("suspended"):
		_list.add_child(UI.label(app.player.suspended, "Strong", true))
	for d in decisions:
		var card := UI.column([UI.label(d.text, "Strong", true), UI.label("Reason: " + d.reason, "", true)], 6)
		if d.appeal:
			card.add_child(UI.label("You wrote: " + d.appeal.text, "Muted", true))
			card.add_child(UI.label("A person will read this and answer here." if d.appeal.accepted == null else "Answer: " + d.appeal.answer, "Muted" if d.appeal.accepted == null else "", true))
		if d.undone:
			var good := UI.label("✓ This decision was undone.", "Strong")
			good.add_theme_color_override("font_color", UI.GOOD)
			card.add_child(good)
		elif not d.appeal:
			_add_appeal(card, int(d.id))
		_list.add_child(UI.panel(card, "Card"))
	if decisions.is_empty():
		_list.add_child(UI.label("Nothing was decided about you.", "Muted"))


func _add_appeal(card: Control, id: int) -> void:
	var words := LineEdit.new()
	words.placeholder_text = "Why is this wrong? You can object once."
	words.max_length = 1000
	words.name = "Words"
	var send := UI.button("Object", func():
		var reply: Dictionary = await app.api.post("me/decisions/%d/appeal" % id, {"text": words.text})
		if not is_inside_tree():
			return
		if reply.ok:
			_fill(reply.data.decisions)
		else:
			app.say(reply.message))
	send.name = "Object"
	card.add_child(UI.row([UI.grow(words), send], 8))
