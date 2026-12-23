extends "res://sections/section.gd"
## 08 Country overview

const SERVICES := {"health": "Health", "education": "Education", "employment": "Employment", "environment": "Environment"}
const ESSENTIALS := {"water": "Water", "food": "Food", "shelter": "Housing", "power": "Power"}


func fill() -> void:
	if tab == "Trends":
		_trends()
		return
	title("WHAT NEEDS ATTENTION")
	var notes: Array = home.warnings()
	if notes.is_empty():
		note("✓ Nothing urgent. All basic needs are met.", "")
	for w in notes.slice(0, 4):
		warning(w)
	if notes.size() > 4:
		note("And %d more. See Recovery for the full list." % (notes.size() - 4))
	goal()
	_needs("BASIC NEEDS", "Share of people's needs that is met", ESSENTIALS)
	line()
	accounts()
	_needs("SERVICES AND WORK", "Yesterday", SERVICES)


## What the next civilization stage asks for.
func goal() -> void:
	var p: Dictionary = home.state.progress
	line()
	if p.next_stage == null:
		title("CIVILIZATION STAGE %d" % home.state.stage)
		note("You have reached the highest stage of this version.")
		return
	title("GOAL: CIVILIZATION STAGE %d" % p.next_stage, "%d of %d days in a row" % [p.days_in_a_row, p.days_needed])
	for step in p.steps:
		var tick := UI.label("✓" if step.done else "○", "Strong")
		tick.add_theme_color_override("font_color", UI.GOOD if step.done else UI.MUTED)
		add(UI.row([tick, UI.label(step.text, "", true)]))


func _needs(name: String, about: String, list: Dictionary) -> void:
	line()
	title(name, about)
	for id in list:
		var value: Variant = home.data.needs_percent[id]
		var label := UI.label(list[id])
		label.custom_minimum_size.x = 120
		var text := UI.label(home.percent(value), "Strong")
		text.custom_minimum_size.x = 96
		text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add(UI.row([label, Meter.new(value) if value != null else UI.grow(Control.new()), text]))


func accounts() -> void:
	title("WHO HAS THE MONEY", "C is the currency")
	for part in [["treasury", "Treasury", "Public money. The government pays for services from it."],
			["companies", "Companies", "Pays for wages, materials and new factories."],
			["households", "Households", "People's savings. They buy food and pay for housing."]]:
		add(UI.panel(UI.column([
			UI.row([UI.grow(UI.label(part[1])), UI.label(UI.money(home.state.money_minor[part[0]]), "Strong")]), UI.label(part[2], "Muted", true)], 0), "Card"))


func _trends() -> void:
	var days: Array = home.data.days
	if days.size() < 2:
		note("Charts appear after two full days.")
		return
	for part in [["WELFARE BY DAY", "welfare", func(v): return UI.number(v, 1) + "%"], ["PRODUCTION BY DAY (GDP)", "gdp_minor", UI.short_money],
			["TREASURY BY DAY", "treasury_minor", UI.short_money], ["COMPANIES BY DAY", "companies_minor", UI.short_money], ["HOUSEHOLDS BY DAY", "households_minor", UI.short_money]]:
		title(part[0])
		add(LineChart.new(days.map(func(d): return d.day), days.map(func(d): return d[part[1]]), part[2]))
