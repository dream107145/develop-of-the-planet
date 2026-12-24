extends "res://screens/screen.gd"
## 04 Planet map and 05 Country selection: the panel shows the planet, or the chosen country.

const Profile := preload("res://view/profile.gd")
const Report := preload("res://view/report.gd")
const Plots := preload("res://view/plots.gd")
const SmallMap := preload("res://view/small_map.gd")
const WIDE := 400
var planet: Dictionary
var charters: Array = []
var package := {}
var chosen := -1
var compared: Array = []
var _map: Control
var _plots := Plots.new()
var _side: Control
var _panel := UI.column([], 9)
var _actions := UI.column([], 6)  # always visible below the scrolling part
var _compare := UI.column([], 8)
var _compare_box: Control
var _count := UI.label("", "Muted")


func _ready() -> void:
	planet = args.planet
	var problem: String = await app.load_map(planet.id)
	if not is_inside_tree():
		return
	if problem:
		app.go("planets")
		app.say(problem)
		return
	_map = MapView.new(app.maps[planet.id])
	_map.still = app.reduced_motion
	_map.inset = Vector4(0, 54, WIDE + 20, 0)
	put(_map, PRESET_FULL_RECT)
	_map.chosen.connect(choose)
	_map.plot_chosen.connect(func(_plot): choose(_map.mine))
	for own in app.countries + ([app.leading] if app.leading else []):
		if own.planet_id == planet.id:
			_map.mine = int(own.slot)
	if _map.mine >= 0:
		_map.set_plots(_plots)
	_map.show_wide(_map.mine)
	var back: Button
	if app.leading and app.leading.planet_id == planet.id:
		back = UI.button("Your country", app.go.bind("overview", {"country": app.leading}))
	elif _own():
		back = UI.button("Your country", app.go.bind("overview", {"country": _own()}))
	else:
		back = UI.button("Back to planets", app.go.bind("planets"))
	back.name = "Back"
	top_strip([Icons.icon("globe", UI.GOLD, 26), UI.label("Planetary map — " + planet.name, "Heading"), _count, UI.grow(Control.new()), with_icon(back, "back", 14)])
	app.place(planet.name)
	var resources := UI.button("Resources", func():
		_map.resources = not _map.resources
		_map.select(_map.selected))
	resources.tooltip_text = "Show or hide where deposits are"
	var tools := UI.column([UI.button("+", func(): _map.zoom_by(1.4)), UI.button("−", func(): _map.zoom_by(1 / 1.4)),
		UI.button("Whole planet", _map.show_all)], 6)
	if _map.mine >= 0:
		tools.add_child(UI.button("My country", func(): _map.focus_on(_map.mine, 0.9)))
	tools.add_child(resources)
	var wide := UI.button("Hide panel", func(): pass)
	wide.name = "HidePanel"
	wide.pressed.connect(func(): _show_side(wide, not _side.visible))
	tools.add_child(wide)
	put(tools, PRESET_BOTTOM_LEFT, 20, -20, 150, -20)
	tools.grow_vertical = GROW_DIRECTION_BEGIN
	if app.globes.get(planet.id):
		var small := SmallMap.new(_map, app.globes[planet.id])
		put(small, PRESET_TOP_LEFT, 20, 74, 270, 74 + small.custom_minimum_size.y)
	var side := UI.panel(UI.column([UI.scroll(_panel), _actions], 12))
	side.get_child(0).get_child(0).size_flags_vertical = SIZE_EXPAND_FILL
	_side = side
	put(side, PRESET_RIGHT_WIDE, -WIDE - 10, 64, -10, -10)
	_compare_box = UI.panel(_compare)
	put(_compare_box, PRESET_BOTTOM_LEFT, 170, -20, 170, -20)
	_compare_box.grow_vertical = GROW_DIRECTION_BEGIN
	_compare_box.visible = false
	app.api.watch(planet.id if app.api.token else "")
	_map.grab_focus(true)
	await refresh()
	if args.has("slot") and is_inside_tree():
		choose(args.slot)


## The player's country on this planet, or nothing. Each planet allows one.
func _own() -> Dictionary:
	for own in app.countries:
		if own.planet_id == planet.id:
			return own
	return {}


func _exit_tree() -> void:
	drop([_plots, _panel, _actions, _compare, _count])


func _show_side(button: Button, on: bool) -> void:
	_side.visible = on
	button.text = "Hide panel" if on else "Show panel"
	_map.inset = Vector4(0, 54, WIDE + 20 if on else 0, 0)
	_map.go_to(_map.in_view().get_center())


func refresh() -> void:
	var reply: Dictionary = await app.api.fetch("planets/%s/charters" % planet.id)
	if not is_inside_tree():
		return
	if not reply.ok:
		app.say(reply.message)
		return
	charters = reply.data.charters
	package = reply.data.starting_package
	var free := charters.filter(func(c): return not c.claimed).size()
	_count.text = "%d of %d countries are free" % [free, charters.size()]
	for own in app.countries:
		if own.planet_id == planet.id:
			_map.mine = int(own.slot)
	_map.show_countries(charters)
	_show_buildings()
	_fill()
	_fill_compare()


## The player's own buildings, seen when they zoom in on their country.
func _show_buildings() -> void:
	for own in app.countries:
		if own.planet_id == planet.id:
			var reply: Dictionary = await app.api.fetch("countries/%s/management" % own.id)
			if reply.ok and is_inside_tree():
				if _map.plots == null:  # founded just now
					_map.set_plots(_plots)
				_plots.show_state(reply.data)


func choose(slot: int) -> void:
	chosen = slot
	_map.select(slot)
	if slot >= 0:
		_map.focus_on(slot, 0.62)
	_fill()


func _fill() -> void:
	if charters.is_empty():
		return
	UI.clear(_panel)
	UI.clear(_actions)
	if chosen < 0:
		_fill_planet()
	else:
		_fill_country(charters[chosen])


func _fill_planet() -> void:
	_panel.add_child(UI.row([Icons.icon("globe", UI.GOLD, 28), UI.label("Map and signs", "Heading")], 12))
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.label("Click a country to see its land. Drag to move. Turn the wheel to go from the whole planet down to single trees.", "Muted", true))
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.label("MAP SIGNS", "Section"))
	for kind in ["forest", "iron", "stone", "fuel"]:
		_panel.add_child(UI.row([Deposit.new(kind), UI.label(UI.words(kind) + " deposit")]))
	var sample := Flag.new({"pattern": "bands", "colors": ["#2c5f9e", "#ffffff", "#ecd09a"], "emblem": "none"}, 24)
	_panel.add_child(UI.row([sample, UI.label("Led by a player (colored land and flag)", "", true)]))
	_panel.add_child(UI.label("“Computer” below the name: no person leads this country.", "Muted", true))
	_panel.add_child(UI.label("No flag means the country is free.", "Muted", true))
	if _own():
		return
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.label("THREE FREE COUNTRIES TO COMPARE", "Section"))
	_panel.add_child(UI.label("One for each type of land. All countries start equally large.", "Muted", true))
	var picks := []
	for profile in PROFILES:
		for c in charters:
			if c.profile == profile and not c.claimed:
				picks.append(int(c.slot))
				_panel.add_child(UI.button("%s  ·  %s" % [c.land_name, PROFILES[profile]], choose.bind(int(c.slot))))
				break
	if picks.size() > 1:
		var all := UI.button("Compare them", func():
			compared = picks
			_fill_compare())
		all.name = "CompareAll"
		_panel.add_child(all)


func _fill_country(c: Dictionary) -> void:
	var title := UI.row([UI.grow(UI.column([UI.label("Country" if c.claimed else "Free territory", "Kicker"), UI.label(c.country.name if c.claimed else c.land_name, "Heading")], -2))])
	if c.claimed:
		title.add_child(Flag.new(c.country.flag, 58))
	_panel.add_child(title)
	if c.claimed:
		_panel.add_child(UI.pair("President", "Computer" if c.country.computer else c.country.player))
		_panel.add_child(UI.pair("Capital", c.country.capital))
		if c.country.computer:
			_panel.add_child(UI.label("No person leads this country. It follows simple rules, has no advantages and trades on the market only.", "Muted", true))
		if app.api.token:
			var more := UI.button("Records and medals", _show_profile.bind(int(c.slot)))
			more.name = "Records"
			_panel.add_child(more)
	else:
		var free := UI.label("✓ Free to claim", "Strong")
		free.add_theme_color_override("font_color", UI.GOOD)
		_panel.add_child(free)
	_panel.add_child(HSeparator.new())
	_panel.add_child(UI.label("LAND", "Section"))
	_panel.add_child(UI.pair("Type", PROFILES[c.profile]))
	_panel.add_child(UI.pair("Sea access", "Yes" if c.coastal else "No"))
	_panel.add_child(UI.pair("Neighbors", str(c.neighbors.size())))
	_panel.add_child(UI.pair("Average trade distance", "%s hubs" % c.average_trade_hubs, "Goods pass through trade hubs on their way. Fewer hubs mean cheaper and faster deliveries."))
	_panel.add_child(UI.label("DEPOSITS", "Section"))
	var signs := HFlowContainer.new()
	signs.add_theme_constant_override("h_separation", 14)
	for kind in c.deposits:
		signs.add_child(UI.row([Deposit.new(kind), UI.label(UI.words(kind))], 5))
	_panel.add_child(signs)
	_panel.add_child(UI.label("HOW MUCH THE LAND YIELDS", "Section"))
	_panel.add_child(UI.label("100% is normal output.", "Muted"))
	for kind in c.quality_percent:
		var q: float = c.quality_percent[kind]
		var name := UI.grow(UI.label(BUILDINGS.get(kind, UI.words(kind)), "Muted"))
		var bar := Meter.new((q - 60) / 0.8, UI.TEAL if q >= 95 else UI.WARN)
		bar.custom_minimum_size.x = 80
		bar.size_flags_horizontal = SIZE_SHRINK_END
		var number := UI.label("%s%%  %s" % [UI.number(q), quality_word(q)], "Strong")
		number.custom_minimum_size.x = 104
		number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		_panel.add_child(UI.row([name, bar, number]))
	if not c.claimed:
		_panel.add_child(HSeparator.new())
		_panel.add_child(UI.label("YOU START WITH", "Section"))
		_panel.add_child(UI.label("The same for every country.", "Muted"))
		_panel.add_child(UI.pair("People", UI.number(package.population)))
		_panel.add_child(UI.pair("Treasury", UI.short_money(package.money_minor.gov)))
		_panel.add_child(UI.pair("Companies' money", UI.short_money(package.money_minor.firm)))
		_panel.add_child(UI.pair("Households' savings", UI.short_money(package.money_minor.home)))
		var count := 0
		for kind in package.buildings:
			count += int(package.buildings[kind])
		_panel.add_child(UI.pair("Buildings", str(count)))
		if _own():
			_actions.add_child(UI.label("You already lead a country on this planet.", "Muted", true))
		else:
			var claim := UI.button("Choose this country" if app.api.token else "Sign in to choose this country", func():
				if app.api.token:
					app.go("create", {"planet": planet, "charter": c, "package": package})
				else:
					app.go("login"), "Primary")
			claim.name = "Claim"
			_actions.add_child(claim)
			var here := int(c.slot)
			_actions.add_child(UI.button("Remove from comparison" if here in compared else "Compare", func():
				if here in compared:
					compared.erase(here)
				else:
					compared.append(here)
					if compared.size() > 3:
						compared.pop_front()
				_fill()
				_fill_compare()))
	_actions.add_child(UI.button("Back to the planet", func():
		choose(-1)
		_map.show_all(), "Quiet"))


func _show_profile(slot: int) -> void:
	var reply: Dictionary = await app.api.fetch("planets/%s/countries/%d/profile" % [planet.id, slot])
	if not is_inside_tree() or chosen != slot:
		return
	if not reply.ok:
		app.say(reply.message)
		return
	UI.clear(_panel)
	for part in Profile.parts(reply.data):
		_panel.add_child(part)
	if not reply.data.computer and slot != _map.mine:
		var report := UI.button("Report a name", Report.open.bind(app, planet.id, reply.data), "Quiet")
		report.name = "Report"
		_panel.add_child(report)
	_panel.add_child(UI.button("Back to the land", _fill, "Quiet"))


func _fill_compare() -> void:
	UI.clear(_compare)
	_compare_box.visible = not compared.is_empty()
	if compared.is_empty():
		return
	var close := UI.button("Close", func():
		compared = []
		_fill()
		_fill_compare(), "Quiet")
	_compare.add_child(UI.row([UI.grow(UI.label("Comparison", "Heading")), close]))
	var grid := GridContainer.new()
	grid.columns = compared.size() + 1
	grid.add_theme_constant_override("h_separation", 26)
	grid.add_theme_constant_override("v_separation", 6)
	_compare.add_child(grid)
	var line := func(title: String, read: Callable):
		grid.add_child(UI.label(title, "Muted"))
		for slot in compared:
			grid.add_child(UI.label(read.call(charters[slot]), "Strong"))
	grid.add_child(Control.new())
	for slot in compared:
		var c: Dictionary = charters[slot]
		grid.add_child(UI.button(c.country.name if c.claimed else c.land_name, choose.bind(slot), "Chosen" if slot == chosen else "Button"))
	line.call("Status", func(c): return "Free" if not c.claimed else "Computer" if c.country.computer else "Taken")
	line.call("Land", func(c): return PROFILES[c.profile])
	line.call("Sea access", func(c): return "Yes" if c.coastal else "No")
	line.call("Trade distance", func(c): return "%s hubs" % c.average_trade_hubs)
	for kind in BUILDINGS:
		line.call(BUILDINGS[kind], func(c): return UI.number(c.quality_percent[kind]) + "%" if c.quality_percent.has(kind) else "No deposit")
	_compare_box.reset_size()
