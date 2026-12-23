extends "res://sections/section.gd"
## 46 Notifications: what happened lately, with a way to the screen about it


func fill() -> void:
	var all: Array = home.state.messages
	add(UI.label("What happened lately", "Heading"))
	if all.is_empty():
		note("Nothing yet. Deliveries, sales and finished buildings appear here.")
	var day := -1
	var seen: float = home.seen_before
	for m in all:
		var hour := int(m.hour)
		if hour / 24 != day:
			day = hour / 24
			title("DAY %d" % (day + 1))
		var time := UI.label("%02d:00" % (hour % 24), "Muted")
		time.custom_minimum_size.x = 52
		var line := UI.row([time, UI.label(m.text, "Strong" if m.number > seen else "", true)])
		var to: Array = home.WHERE.get(m.screen, [])
		if to:
			var b := UI.button("Show", func(): home.open(to[0], to[1]), "Quiet")
			b.name = "Show"
			line.add_child(b)
		add(UI.panel(line, "Card"))


func enter() -> void:
	home.mark_read()


func renew() -> void:
	home.mark_read()
