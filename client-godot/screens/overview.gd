extends "res://screens/screen.gd"
## 08 Country overview

const WIDE := 470
const SERVICES := {"health": "Health", "education": "Education", "employment": "Employment", "environment": "Environment"}
const ESSENTIALS := {"water": "Water", "food": "Food", "shelter": "Housing", "power": "Power"}
var country: Dictionary
var data := {}
var _map: Control
var _top := UI.row([], 26)
var _panel := UI.column([], 9)
var _tabs := UI.row([], 6)
var _tab := "Overview"
var _next: Label
var _until := 0.0


func _ready() -> void:
	country = args.country
	var problem: String = await app.load_map(country.planet_id)
	if not is_inside_tree():
		return
	if problem:
		app.go("menu")
		app.say(problem)
		return
	_map = MapView.new(app.maps[country.planet_id])
	_map.still = app.reduced_motion
	_map.inset = Vector4(0, 64, WIDE + 20, 0)
	_map.mine = int(country.slot)
	put(_map, PRESET_FULL_RECT)
	_map.focus_on(int(country.slot), 0.62)
	_map.chosen.connect(func(slot):
		app.go("map", {"planet": {"id": country.planet_id, "name": country.planet}, "slot": slot}))
	var strip := UI.panel(_top, "Strip")
	put(strip, PRESET_TOP_WIDE, 0, 0, 0, 64)
	var nav := UI.column([
		UI.button("My country", func(): _map.focus_on(int(country.slot), 0.62)),
		UI.button("Planet map", app.go.bind("map", {"planet": {"id": country.planet_id, "name": country.planet}})),
		UI.button("Main menu", app.go.bind("menu"))], 6)
	put(nav, PRESET_BOTTOM_LEFT, 20, -160, 150, -20)
	var side := UI.panel(UI.column([_tabs, UI.scroll(_panel)], 12))
	side.get_child(0).get_child(1).size_flags_vertical = SIZE_EXPAND_FILL
	put(side, PRESET_RIGHT_WIDE, -WIDE - 10, 74, -10, -10)
	_panel.add_child(UI.label("Loading…", "Muted"))
	app.api.watch(country.planet_id)
	await refresh()


func refresh() -> void:
	var reply: Dictionary = await app.api.fetch("countries/%s/dashboard" % country.id)
	if not is_inside_tree():
		return
	if not reply.ok:
		app.say(reply.message)
		return
	data = reply.data
	_until = Time.get_unix_time_from_datetime_string(data.planet.next_update.left(19)) - Time.get_unix_time_from_datetime_string(data.planet.server_time.left(19)) + Time.get_ticks_msec() / 1000.0
	_fill()
	var all: Dictionary = await app.api.fetch("planets/%s/charters" % country.planet_id)
	if all.ok and is_inside_tree():
		_map.show_countries(all.data.charters)


func _process(_delta: float) -> void:
	if _next == null:
		return
	var left := _until - Time.get_ticks_msec() / 1000.0
	if data.planet.behind_minutes > 2:
		_next.text = "Catching up on missed hours"
	else:
		_next.text = "Next update in %d min" % ceili(left / 60) if left > 0 else "Updating now…"


func _percent(value: Variant) -> String:
	return "No data yet" if value == null else UI.number(value, 0 if value == roundf(value) else 1) + "%"


func _fill() -> void:
	var place := _panel.get_parent().get_parent() as ScrollContainer
	var at := place.scroll_vertical
	var c: Dictionary = data.country
	UI.clear(_top)
	_top.add_child(UI.row([Flag.new(c.flag, 58), UI.column([UI.label(c.name, "Strong"), UI.label("Capital: " + c.capital, "Muted")], -2)], 12))
	for part in [["Treasury", UI.short_money(data.money_minor.treasury)], ["People", UI.number(c.population)],
			["Food reserve", "%s days" % UI.number(data.food_reserve_days, 1)], ["Welfare", _percent(data.welfare)]]:
		_top.add_child(VSeparator.new())
		_top.add_child(UI.column([UI.label(part[0], "Muted"), UI.label(part[1], "Strong")], -2))
	_top.add_child(UI.grow(Control.new()))
	var clock := UI.label("Day %d, %02d:00" % [data.planet.day, data.planet.hour], "Strong")
	_next = UI.label("", "Muted")
	var time := UI.column([clock, _next], -2)
	time.tooltip_text = "Planet time. One hour here takes one real hour. The numbers change once an hour."
	_top.add_child(time)
	UI.clear(_tabs)
	for tab in ["Overview", "Money", "Goods", "Buildings"]:
		var b := UI.grow(UI.button(tab, func():
			_tab = tab
			_fill(), "Chosen" if tab == _tab else "Button"))
		b.name = tab
		_tabs.add_child(b)
	UI.clear(_panel)
	match _tab:
		"Overview":
			_overview()
		"Money":
			_money()
		"Goods":
			_goods()
		"Buildings":
			_buildings()
	await get_tree().process_frame
	if is_instance_valid(place):
		place.scroll_vertical = at


func _overview() -> void:
	_panel.add_child(UI.label("WHAT NEEDS ATTENTION", "Section"))
	if data.briefing.is_empty():
		_panel.add_child(UI.label("✓ Nothing urgent. All basic needs are met.", "", true))
	for note in data.briefing:
		var tag := UI.label({"critical": "URGENT", "warning": "WARNING", "info": "NOTE"}[note.level], "Section")
		tag.add_theme_color_override("font_color", {"critical": UI.BAD, "warning": UI.WARN, "info": UI.MUTED}[note.level])
		_panel.add_child(UI.panel(UI.column([tag, UI.label(note.text, "", true)], 2), "Card"))
	_needs("BASIC NEEDS", "Share of people's needs that is met", ESSENTIALS)
	_panel.add_child(HSeparator.new())
	_accounts()
	_needs("SERVICES AND WORK", "Yesterday", SERVICES)
	var days: Array = data.days
	if days.size() >= 2:
		_panel.add_child(UI.label("WELFARE BY DAY", "Section"))
		_panel.add_child(LineChart.new(days.map(func(d): return d.day), days.map(func(d): return d.welfare), func(v): return UI.number(v, 1) + "%"))


func _needs(title: String, note: String, list: Dictionary) -> void:
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.row([UI.grow(UI.label(title, "Section")), UI.label(note, "Muted")]))
	for id in list:
		var value: Variant = data.needs_percent[id]
		var name := UI.label(list[id])
		name.custom_minimum_size.x = 120
		var text := UI.label(_percent(value), "Strong")
		text.custom_minimum_size.x = 96
		text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_panel.add_child(UI.row([name, Meter.new(value) if value != null else UI.grow(Control.new()), text]))


func _accounts() -> void:
	_panel.add_child(UI.row([UI.grow(UI.label("WHO HAS THE MONEY", "Section")), UI.label("C is the currency", "Muted")]))
	for part in [["treasury", "Treasury", "Public money. The government pays for services from it."],
			["companies", "Companies", "Pays for wages, materials and new factories."],
			["households", "Households", "People's savings. They buy food and pay for housing."]]:
		_panel.add_child(UI.panel(UI.column([
			UI.row([UI.grow(UI.label(part[1])), UI.label(UI.money(data.money_minor[part[0]]), "Strong")]), UI.label(part[2], "Muted", true)], 0), "Card"))


func _money() -> void:
	_accounts()
	if data.money_minor.public_debt:
		_panel.add_child(UI.pair("Public debt", UI.money(data.money_minor.public_debt), "Borrowed money that the treasury must pay back.", UI.WARN))
	_panel.add_child(UI.pair("Income tax", UI.number(data.country.income_tax_percent, 1) + "%"))
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.label("YESTERDAY", "Section"))
	var days: Array = data.days
	if days.is_empty():
		_panel.add_child(UI.label("The first daily report arrives at the end of the first full day.", "Muted", true))
		return
	var last: Dictionary = days[-1]
	for part in [["Value of everything produced (GDP)", last.gdp_minor], ["Companies' profit", last.company_profit_minor], ["Treasury: income minus spending", last.treasury_change_minor]]:
		var value: float = part[1]
		_panel.add_child(UI.pair(part[0], ("+" if value > 0 else "") + UI.money(value) if part[0] != "Value of everything produced (GDP)" else UI.money(value), "", UI.BAD if value < 0 else UI.TEXT))
	if days.size() >= 2:
		for part in [["TREASURY BY DAY", "treasury_minor"], ["COMPANIES BY DAY", "companies_minor"], ["HOUSEHOLDS BY DAY", "households_minor"]]:
			_panel.add_child(HSeparator.new())
			_panel.add_child(UI.label(part[0], "Section"))
			_panel.add_child(LineChart.new(days.map(func(d): return d.day), days.map(func(d): return d[part[1]]), UI.money))


func _goods() -> void:
	_panel.add_child(UI.label("GOODS IN STORAGE", "Section"))
	_panel.add_child(UI.label("Counted in lots. One lot of food feeds 1,000 people for a day.", "Muted", true))
	var used: float = data.storage_lots.used
	_panel.add_child(UI.pair("Storage used", "%s of %s lots" % [UI.number(used), UI.number(data.storage_lots.capacity)]))
	_panel.add_child(HSeparator.new())
	var names: Array = data.stock_lots.keys()
	names.sort()
	for id in names:
		_panel.add_child(UI.pair(UI.words(id), "%s lots" % UI.number(data.stock_lots[id])))


func _buildings() -> void:
	_panel.add_child(UI.label("BUILDINGS", "Section"))
	_panel.add_child(UI.label("They work on their own. Building new ones comes in a later version.", "Muted", true))
	_panel.add_child(HSeparator.new())
	for b in data.buildings:
		_panel.add_child(UI.pair(b.name, str(int(b.count))))
