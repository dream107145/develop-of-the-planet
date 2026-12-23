extends "res://sections/section.gd"
## 29 Goals: the civilization stages, what is missing, and a few useful next steps

const STAGES := [["Charter", "A new country with farms, homes, water and power"], ["Economic Base", "Meet the basic needs, build something and trade. Opens mines, mills and contracts"], ["Industry and Services", "Make industrial goods and keep the finances sound. Opens upgrades and machinery"]]


func fill() -> void:
	var s: Dictionary = home.state
	title("USEFUL NEXT STEPS", "Advice, not orders")
	for step in s.next_steps:
		var go := UI.button("Show me", _show.bind(step))
		go.name = "Step_" + (step.type if step.type else step.screen)
		go.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		add(UI.panel(UI.row([UI.grow(UI.column([UI.label(step.text, "Strong", true), UI.label(step.why, "Muted", true)], 2)), go], 14), "Card"))
	if s.next_steps.is_empty():
		note("Nothing in particular. Your country is doing well.")
	line()
	title("CIVILIZATION STAGES", "You are in stage %d" % s.stage)
	for n in STAGES.size():
		var stage := n + 1
		var here: bool = s.progress.next_stage == stage
		var tick := UI.label("✓" if stage <= s.stage else "○", "Strong")
		tick.add_theme_color_override("font_color", UI.GOOD if stage <= s.stage else UI.MUTED)
		var words := UI.column([UI.label("%d  %s" % [stage, STAGES[n][0]], "Strong"), UI.label(STAGES[n][1], "Muted", true)], 2)
		if here:
			for step in s.progress.steps:
				var mark := UI.label("✓" if step.done else "○")
				mark.add_theme_color_override("font_color", UI.GOOD if step.done else UI.MUTED)
				words.add_child(UI.row([mark, UI.label(step.text, "", true)]))
			words.add_child(UI.label("All of this must be true for %d days in a row. So far: %d." % [s.progress.days_needed, s.progress.days_in_a_row], "Muted", true))
		add(UI.panel(UI.row([tick, UI.grow(words)], 12), "Card"))
	note("A stage opens new buildings. It is never lost again.")
	line()
	title("COMPARE WITH OTHERS")
	var rank := UI.button("See the rankings", func(): home.open("rankings"))
	rank.name = "ToRankings"
	add(UI.row([UI.grow(UI.label("Your score has seven parts. The rankings show which one can grow most.", "Muted", true)), rank]))


func _show(step: Dictionary) -> void:
	if step.screen == "building":
		home.open_type(step.type)
	elif step.type:
		home.open("build", "Catalog")
		home.section.pick(step.type)
	else:
		var to: Array = home.WHERE[step.screen]
		home.open(to[0], to[1])
