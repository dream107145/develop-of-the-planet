extends "res://sections/section.gd"
## 08 Country overview

const Ring := preload("res://view/ring.gd")
const SERVICES := {"health": "Health", "education": "Education", "employment": "Employment", "environment": "Environment"}
const ESSENTIALS := {"water": "Water", "food": "Food", "shelter": "Housing", "power": "Power"}


func fill() -> void:
	if tab == "Trends":
		_trends()
		return
	_metrics()
	line()
	title("WHAT NEEDS ATTENTION")
	var notes: Array = home.warnings()
	if notes.is_empty():
		note("✓ Nothing urgent. All basic needs are met.", "")
	for w in notes.slice(0, 4):
		warning(w)
	if notes.size() > 4:
		note("And %d more. See Recovery for the full list." % (notes.size() - 4))
	line()
	_balance()
	goal()
	_needs("BASIC NEEDS", "Share of people's needs that is met", ESSENTIALS)
	line()
	accounts()
	_projects()
	_needs("SERVICES AND WORK", "Yesterday", SERVICES)


## Four cards with the numbers that say most about the country.
func _metrics() -> void:
	var days: Array = home.data.days
	title("KEY ECONOMIC METRICS")
	var made := "–"
	var change := "After the first whole day"
	var color := UI.MUTED
	if days:
		made = UI.short_money(days[-1].gdp_minor)
		change = "Yesterday"
		if days.size() > 1 and days[-2].gdp_minor:
			var percent: float = 100.0 * (days[-1].gdp_minor / days[-2].gdp_minor - 1)
			change = "%s%s%% in a day" % ["+" if percent >= 0 else "", UI.number(percent, 1)]
			color = UI.GOOD if percent >= 0 else UI.BAD
	var count := 0.0
	var running := 0.0
	var works := 0.0
	for b in home.state.buildings:
		count += b.count
		if not b.outputs_lots.is_empty() or not b.full_inputs_lots.is_empty():
			works += b.count
			running += b.count * b.running_percent
	running /= maxf(1, works)
	var nets := 0.0
	for id in ["water", "shelter", "power"]:
		nets += (home.data.needs_percent[id] if home.data.needs_percent[id] != null else 0.0) / 3
	var projects: int = home.state.projects.size()
	add(UI.row([UI.stat("Production (GDP)", made, change, color), UI.stat("Buildings", UI.number(count), "%d under construction" % projects if projects else "Nothing under construction")], 10))
	add(UI.row([UI.stat("Industrial output", "High" if running >= 90 else "Medium" if running >= 60 else "Low", "%s of what is possible" % share(roundf(running)), UI.MUTED, Meter.new(running, UI.TEAL)),
		UI.stat("Infrastructure", share(roundf(nets)) if nets else "–", "Homes, water and power", UI.MUTED, Ring.new(nets))], 10))


## What comes in against what goes out.
func _balance() -> void:
	title("RESOURCE BALANCE")
	var days: Array = home.data.days
	if days:
		var change: float = days[-1].treasury_change_minor
		_flow("Treasury", ("+" if change >= 0 else "") + UI.money(change) + " a day", "Surplus" if change >= 0 else "Deficit", change >= 0)
	var food: Dictionary = home.state.stock.get("food", {})
	if food:
		var more: float = food.made_lots - food.used_lots
		_flow("Food", ("+" if more >= 0 else "") + UI.number(more, 1) + " lots a day", "Surplus" if more >= 0 else "Deficit", more >= 0)
	var power: Variant = home.data.needs_percent.power
	if power != null:
		_flow("Power", share(power) + " of what is needed", "Stable" if power >= 99 else "Shortage", power >= 99)


func _flow(name: String, value: String, word: String, good: bool) -> void:
	var state := UI.label(word)
	state.add_theme_color_override("font_color", UI.GOOD if good else UI.WARN)
	state.custom_minimum_size.x = 80
	state.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add(UI.row([UI.grow(UI.label(name + ":", "Muted")), UI.label(value, "Strong"), state], 12))


func _projects() -> void:
	line()
	title("ACTIVE PROJECTS")
	if home.state.projects.is_empty():
		note("Nothing is being built.")
	for p in home.state.projects:
		pair("• " + UI.words(p.type) + ("" if p.from_level < 0 else ", level %d" % (p.from_level + 2)), share(roundf(100.0 * p.hours_done / p.hours)))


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
