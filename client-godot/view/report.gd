extends RefCounted
## The form to report a name. A person reads every report; nothing happens by itself.

const UI := preload("res://ui.gd")
const WHAT := {"country": "Name of the country", "capital": "Name of the capital", "player": "Name of the president"}
const REASONS := {"offensive": "Insulting or hateful", "impersonation": "Pretends to be somebody else", "personal": "Shows personal data", "other": "Something else"}


## A window over the open screen, so that the hourly redraw does not wipe what is being written.
static func open(app: Control, planet: String, p: Dictionary) -> void:
	var shade := ColorRect.new()
	shade.color = Color(0, 0, 0, 0.55)
	var leave := shade.queue_free
	var what := OptionButton.new()
	for id in WHAT:
		what.add_item("%s: %s" % [WHAT[id], {"country": p.name, "capital": p.capital, "player": p.player}[id]])
	var reason := OptionButton.new()
	for id in REASONS:
		reason.add_item(REASONS[id])
	var words := LineEdit.new()
	words.placeholder_text = "What should we know? (optional)"
	words.max_length = 300
	var problem := UI.label("", "Error", true)
	for choice in [what, reason]:
		choice.clip_text = true
		choice.fit_to_longest_item = false
	var send := UI.button("Send the report", func(): pass, "Primary")
	send.name = "SendReport"
	send.pressed.connect(func():
		send.disabled = true
		var body := {"what": WHAT.keys()[what.selected], "reason": REASONS.keys()[reason.selected], "note": words.text}
		var reply: Dictionary = await app.api.post("planets/%s/countries/%d/report" % [planet, int(p.slot)], body)
		if not is_instance_valid(send) or not send.is_inside_tree():
			return
		send.disabled = false
		problem.text = reply.message
		if reply.ok:
			app.say(reply.data.message)
			leave.call())
	var form := UI.column([UI.label("REPORT A NAME", "Section"), UI.label("A person reads your report and decides. The president does not learn who sent it.", "Muted", true),
		what, reason, words, problem, UI.row([UI.grow(send), UI.grow(UI.button("Cancel", leave))], 8)], 8)
	var box := UI.panel(form)
	box.custom_minimum_size.x = 460
	var middle := CenterContainer.new()
	middle.add_child(box)
	shade.add_child(middle)
	app.screen.add_child(shade)
	for c in [shade, middle]:
		c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	words.grab_focus()
