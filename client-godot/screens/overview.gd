extends "res://screens/screen.gd"
## The country screen: the map, the top bar, the navigation and one open section (see sections/).

const Plots := preload("res://view/plots.gd")
const Coach := preload("res://view/coach.gd")
const SECTIONS := {  # name: label, script, tabs, panel width
	"overview": ["Overview", preload("res://sections/overview.gd"), ["Now", "Trends"], 480],
	"goals": ["Goals", preload("res://sections/goals.gd"), [], 520],
	"build": ["Build", preload("res://sections/build.gd"), ["Catalog", "Projects"], 480],
	"economy": ["Economy", preload("res://sections/economy.gd"), ["Accounts", "Budget", "Production", "Stock"], 960],
	"trade": ["Trade", preload("res://sections/trade.gd"), ["Market", "Orders", "Contracts", "Shipments"], 960],
	"people": ["People", preload("res://sections/people.gd"), ["Jobs", "Welfare"], 640],
	"policies": ["Policies", preload("res://sections/policies.gd"), [], 480],
	"recovery": ["Recovery", preload("res://sections/recovery.gd"), [], 560],
	"autopilot": ["Autopilot", preload("res://sections/autopilot.gd"), [], 720],
	"rankings": ["Rankings", preload("res://sections/rankings.gd"), ["Foundation", "Growth", "Established"], 760],
	"profile": ["Profile", preload("res://sections/profile.gd"), [], 560],
	"messages": ["Messages", preload("res://sections/messages.gd"), [], 560],
	"building": ["", preload("res://sections/building.gd"), [], 480],
}
const WHERE := {  # what the server calls the place that fixes something: section and tab
	"stock": ["economy", "Stock"], "production": ["economy", "Production"], "economy": ["economy", "Accounts"], "people": ["people", "Jobs"], "build": ["build", "Catalog"],
	"projects": ["build", "Projects"], "recovery": ["recovery", ""], "market": ["trade", "Market"], "orders": ["trade", "Orders"], "shipments": ["trade", "Shipments"], "contracts": ["trade", "Contracts"], "autopilot": ["autopilot", ""],
	"policies": ["policies", ""], "profile": ["profile", ""]}
const NAV := 150
var country: Dictionary
var data := {}  # the dashboard
var state := {}  # what can be managed
var panel := UI.column([], 9)
var footer := UI.column([], 6)  # the main action, always visible below the scrolling part
var plots := Plots.new()
var coach: Control  # the tutorial, on the practice planet only
var section: RefCounted
var section_name := ""
var busy := false
var seen_before := -1.0  # messages up to this number were read before the list was opened
var _sections := {}
var _map: Control
var _side: PanelContainer
var _top := UI.row([], 26)
var _tabs := UI.row([], 6)
var _nav := UI.column([], 6)
var _next: Label
var _until := 0.0
var _wide := 0


func _ready() -> void:
	country = args.country
	app.leading = country
	var problem: String = await app.load_map(country.planet_id)
	if not is_inside_tree():
		return
	if problem:
		app.go("menu")
		app.say(problem)
		return
	_map = MapView.new(app.maps[country.planet_id])
	_map.still = app.reduced_motion
	_map.mine = int(country.slot)
	_map.set_plots(plots)
	put(_map, PRESET_FULL_RECT)
	_map.chosen.connect(func(slot):
		if slot != int(country.slot):
			app.go("map", {"planet": {"id": country.planet_id, "name": country.planet}, "slot": slot}))
	_map.plot_chosen.connect(_choose_plot)
	put(UI.panel(_top, "Strip"), PRESET_TOP_WIDE, 0, 0, 0, 64)
	_nav.size_flags_horizontal = SIZE_EXPAND_FILL
	var menu := ScrollContainer.new()  # large text may need more height than the window has
	menu.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	menu.follow_focus = true
	menu.add_child(_nav)
	put(UI.panel(menu), PRESET_LEFT_WIDE, 10, 74, NAV + 10, -10)
	var middle := UI.scroll(panel)
	middle.size_flags_vertical = SIZE_EXPAND_FILL
	_side = UI.panel(UI.column([_tabs, middle, footer], 12))
	put(_side, PRESET_RIGHT_WIDE)
	if country.get("practice"):
		coach = Coach.new(self)
		_side.get_child(0).add_child(coach)
		_side.get_child(0).move_child(coach, 0)
		put(coach.frame, PRESET_TOP_LEFT)
	panel.add_child(UI.label("Loading…", "Muted"))
	for id in SECTIONS:
		_sections[id] = SECTIONS[id][1].new(self, SECTIONS[id][2], SECTIONS[id][3])
	section = _sections.overview
	section_name = "overview"
	_arrange()
	resized.connect(_arrange)
	focus_country()
	app.api.watch(country.planet_id)
	await refresh()


func _arrange() -> void:
	_wide = section.width()
	var wide: int = mini(_wide, int(size.x) - NAV - 40)
	_side.offset_left = -wide - 10
	_side.offset_right = -10
	_side.offset_top = 74
	_side.offset_bottom = -10
	_map.inset = Vector4(NAV + 20, 64, wide + 20, 0)


func focus_country() -> void:
	_map.focus_on(int(country.slot), 0.92)


## Open an area of the screen, and one of its tabs if given.
func open(name: String, tab := "") -> void:
	if state.is_empty():
		return
	var next: RefCounted = _sections[name]
	if section != next:
		section.leave()
		section = next
		section_name = name
		_arrange()
		if section.width() < 700:
			focus_country()
	if tab:
		section.tab = tab
	panel.get_parent().get_parent().scroll_vertical = 0
	fill()
	section.enter()
	if coach:
		coach.moved()


func _choose_plot(n: int) -> void:
	if state.is_empty():
		return
	if section_name == "build" and section.chosen:
		section.place(n)
		return
	var spot: Dictionary = plots.spot(n)
	if spot.is_empty():
		return
	if spot.level < 0:
		open("build", "Projects")
	elif _sections.building.show_plot(n):
		if section_name == "building":
			section.enter()
			fill()
		else:
			open("building")


## Show a building type: one that stands, or the place in the catalog to build it.
func open_type(type: String) -> void:
	for n in plots.places.size():
		if plots.spot(n).get("type") == type and plots.spot(n).level >= 0:
			_choose_plot(n)
			return
	for o in state.catalog:
		if o.type == type and o.locked != null:
			app.say("%s: %s" % [UI.words(type), o.locked])
			return
	open("build", "Catalog")
	section.pick(type)


## Show one good on the market.
func trade(id: String) -> void:
	open("trade", "Market")
	if await _loaded(section):
		section.choose(id)


## The public page of a country; -1 is the player's own.
func show_profile(slot := -1) -> void:
	open("overview")  # leaves an open profile first, so that the new one is loaded
	_sections.profile.slot = slot
	open("profile")


func _loaded(s: RefCounted) -> bool:
	while s.view.is_empty() and section == s:
		await get_tree().process_frame
	return section == s


func building(type: String) -> Dictionary:
	for b in state.buildings:
		if b.type == type:
			return b
	return {}


## Everything that needs attention, worst first, each with the area that fixes it.
func warnings() -> Array:
	var all: Array = state.warnings.duplicate()
	var named := all.map(func(w): return w.get("resource"))
	for b in data.briefing:
		if b.about == null or not b.about in named:  # not the same shortage twice
			all.append(b)
	for w in all:
		var to: Array = WHERE.get(w.get("screen", ""), ["", ""])
		w.screen_section = to[0]
		w.screen_tab = to[1]
	all.sort_custom(func(a, b): return ["critical", "warning", "info"].find(a.level) < ["critical", "warning", "info"].find(b.level))
	return all


func refresh() -> void:
	var path := "countries/%s/" % country.id
	var reply: Dictionary = await app.api.fetch(path + "dashboard")
	if not is_inside_tree():
		return
	var more: Dictionary = await app.api.fetch(path + "management") if reply.ok else reply
	if not is_inside_tree():
		return
	if not more.ok:
		app.say(more.message)
		return
	data = reply.data
	_until = Time.get_unix_time_from_datetime_string(data.planet.next_update.left(19)) - Time.get_unix_time_from_datetime_string(data.planet.server_time.left(19)) + Time.get_ticks_msec() / 1000.0
	_show(more.data)
	var all: Dictionary = await app.api.fetch("planets/%s/charters" % country.planet_id)
	if all.ok and is_inside_tree():
		_map.show_countries(all.data.charters)


func _show(management: Dictionary) -> void:
	state = management
	plots.show_state(state)
	fill()
	section.renew()
	if coach:
		coach.renew()


## Send one decision. If no answer comes, ask again with the same key, so it can never count twice.
func act(method: int, path: String, body: Variant = null) -> bool:
	if busy:
		return false
	busy = true
	var key := Crypto.new().generate_random_bytes(16).hex_encode()
	var reply := {}
	for attempt in 3:
		reply = await app.api.send(method, "countries/%s/%s" % [country.id, path], body, {"Idempotency-Key": key})
		if reply.status != 0 or not is_inside_tree():
			break
		await get_tree().create_timer(1.0).timeout
	busy = false
	if not is_inside_tree():
		return false
	if not reply.ok:
		app.say(reply.message)
		return false
	_show(reply.data.management)
	return true


func _process(_delta: float) -> void:
	if _next == null:
		return
	var left := _until - Time.get_ticks_msec() / 1000.0
	if data.planet.practice:
		_next.text = "Practice: you move the time"
	elif data.planet.behind_minutes > 2:
		_next.text = "Catching up on missed hours"
	else:
		_next.text = "Next update in %d min" % ceili(left / 60) if left > 0 else "Updating now…"


func percent(value: Variant) -> String:
	return "No data yet" if value == null else UI.number(value, 0 if value == roundf(value) else 1) + "%"


## Lines on the map to and from the countries that goods travel between.
func show_routes(shipments: Array) -> void:
	var routes := []
	for s in shipments:
		if s.partner.slot != null:
			routes.append({"slot": int(s.partner.slot), "incoming": s.incoming})
	if routes == _map.routes:
		return
	_map.routes = routes
	if routes:
		_map.focus_on(int(country.slot), 0.92, routes.map(func(r): return r.slot))
	else:
		focus_country()


func unread() -> int:
	var last: float = app.seen.get(country.id, -1.0)
	return state.messages.filter(func(m): return m.number > last).size()


func mark_read() -> void:
	if state.messages.is_empty():
		return
	var last: float = app.seen.get(country.id, -1.0)
	if state.messages[0].number > last:
		seen_before = last
		app.seen[country.id] = state.messages[0].number
		app.save_settings()
	fill()


func fill() -> void:
	if section.width() != _wide:
		_arrange()
		focus_country()
	var place := panel.get_parent().get_parent() as ScrollContainer
	var at := place.scroll_vertical
	_fill_top()
	UI.clear(_nav)
	for id in SECTIONS:
		if SECTIONS[id][0]:
			var on: bool = id == section_name or (id == "build" and section_name == "building")
			_nav_button(SECTIONS[id][0] + (" ●" if id == "autopilot" and state.autopilot.on else ""), show_profile if id == "profile" else open.bind(id), on, unread() if id == "messages" else 0)
	_nav.add_child(HSeparator.new())
	_nav_button("Planet map", app.go.bind("map", {"planet": {"id": country.planet_id, "name": country.planet}}))
	_nav_button("Main menu", app.go.bind("menu"))
	UI.clear(_tabs)
	_tabs.visible = section.tabs.size() > 1
	for tab in section.tabs:
		var b := UI.grow(UI.button(tab, func():
			section.tab = tab
			place.scroll_vertical = 0
			fill(), "Chosen" if tab == section.tab else "Button"))
		b.name = tab
		_tabs.add_child(b)
	UI.clear(panel)
	UI.clear(footer)
	section.fill()
	footer.visible = footer.get_child_count() > 0
	await get_tree().process_frame
	if is_instance_valid(place):
		place.scroll_vertical = at


func _nav_button(text: String, action: Callable, on := false, count := 0) -> void:
	var b := UI.button("%s (%d)" % [text, count] if count else text, action, "Chosen" if on else "Button")
	b.name = "Nav_" + text.replace(" ", "").replace("●", "")
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	_nav.add_child(b)


func _fill_top() -> void:
	var c: Dictionary = data.country
	UI.clear(_top)
	_top.add_child(UI.row([Flag.new(c.flag, 58), UI.column([UI.label(c.name, "Strong"), UI.label("Capital: " + c.capital, "Muted")], -2)], 12))
	for part in [["Treasury", UI.short_money(state.money_minor.treasury)], ["Companies", UI.short_money(state.money_minor.companies)], ["People", UI.number(c.population)],
			["Food reserve", "%s days" % UI.number(data.food_reserve_days, 1)], ["Welfare", percent(data.welfare)], ["Civilization", "Stage %d" % state.stage]]:
		_top.add_child(VSeparator.new())
		_top.add_child(UI.column([UI.label(part[0], "Muted"), UI.label(part[1], "Strong")], -2))
	_top.add_child(UI.grow(Control.new()))
	var clock := UI.label("Day %d, %02d:00" % [data.planet.day, data.planet.hour], "Strong")
	_next = UI.label("", "Muted")
	var time := UI.column([clock, _next], -2)
	time.tooltip_text = "On the practice planet, time only passes when you say so." if data.planet.practice else "Planet time. One hour here takes one real hour. The numbers change once an hour."
	_top.add_child(time)
