extends "res://screens/screen.gd"
## The country screen: the map, the top bar, the navigation and one open section (see sections/).

const Plots := preload("res://view/plots.gd")
const Coach := preload("res://view/coach.gd")
const TopBar := preload("res://view/top_bar.gd")
const SECTIONS := {  # name: label, script, tabs, panel width, icon, small title, title
	"overview": ["Overview", preload("res://sections/overview.gd"), ["Now", "Trends"], 480, "overview", "", "National overview"],
	"goals": ["Goals", preload("res://sections/goals.gd"), [], 520, "goals", "National advancement", "Goals and civilization"],
	"build": ["Construction", preload("res://sections/build.gd"), ["Catalog", "Projects"], 500, "build", "Choose what to build", "Construction"],
	"economy": ["Economy", preload("res://sections/economy.gd"), ["Accounts", "Budget", "Production", "Stock"], 980, "economy", "Money, goods and production", "National economy"],
	"trade": ["Trade", preload("res://sections/trade.gd"), ["Market", "Orders", "Contracts", "Shipments"], 980, "trade", "Planetary exchange", "Planetary marketplace"],
	"people": ["People", preload("res://sections/people.gd"), ["Jobs", "Welfare"], 640, "people", "Work and living standards", "Population and welfare"],
	"policies": ["Policies", preload("res://sections/policies.gd"), [], 500, "policies", "Decisions of the president", "National policies"],
	"recovery": ["Recovery", preload("res://sections/recovery.gd"), [], 580, "recovery", "Shortages, debt and emergency supplies", "Economic recovery"],
	"autopilot": ["Autopilot", preload("res://sections/autopilot.gd"), [], 740, "autopilot", "Rules for the time you are away", "National automation"],
	"rankings": ["Rankings", preload("res://sections/rankings.gd"), ["Foundation", "Growth", "Established"], 800, "rankings", "Planetary leaderboard", "Planetary rankings"],
	"profile": ["", preload("res://sections/profile.gd"), [], 580, "profile", "History, records and medals", "National profile"],
	"messages": ["", preload("res://sections/messages.gd"), [], 580, "messages", "Construction, trade and deliveries", "Notifications"],
	"building": ["", preload("res://sections/building.gd"), [], 500, "factory", "One of your buildings", "Building operations"],
}
const TAB_ICONS := {"Now": "overview", "Trends": "economy", "Catalog": "home", "Projects": "build", "Accounts": "coins", "Budget": "policies", "Production": "chain", "Stock": "box",
	"Market": "cart", "Orders": "contract", "Contracts": "trade", "Shipments": "truck", "Jobs": "people", "Welfare": "smile", "Foundation": "home", "Growth": "economy", "Established": "star"}
const WHERE := {  # what the server calls the place that fixes something: section and tab
	"stock": ["economy", "Stock"], "production": ["economy", "Production"], "economy": ["economy", "Accounts"], "people": ["people", "Jobs"], "build": ["build", "Catalog"],
	"projects": ["build", "Projects"], "recovery": ["recovery", ""], "market": ["trade", "Market"], "orders": ["trade", "Orders"], "shipments": ["trade", "Shipments"], "contracts": ["trade", "Contracts"], "autopilot": ["autopilot", ""],
	"policies": ["policies", ""], "profile": ["profile", ""]}
const NAV := 116
const HIGH := TopBar.HIGH
var country: Dictionary
var data := {}  # the dashboard
var _asked := 0  # number of the last question to the server
var _shown := 0  # number of the question whose answer is on the screen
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
var _top := TopBar.new()
var _menu := UI.column([], 4)  # opened by the country's name
var _menu_box: PanelContainer
var _head := UI.row([], 12)
var _tabs := UI.row([], 6)
var _nav := UI.column([], 0)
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
	_map.ground_chosen.connect(func(place):
		if section_name == "build":
			section.choose_site(place))
	put(_top, PRESET_TOP_WIDE, 0, 0, 0, HIGH)
	_top.country.pressed.connect(func(): _menu_box.visible = not _menu_box.visible)
	_nav.size_flags_horizontal = SIZE_EXPAND_FILL
	var menu := ScrollContainer.new()  # large text may need more height than the window has
	menu.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	menu.follow_focus = true
	menu.add_child(_nav)
	put(UI.panel(menu, "Rail"), PRESET_LEFT_WIDE, 0, HIGH, NAV, 0)
	var middle := UI.scroll(panel)
	middle.size_flags_vertical = SIZE_EXPAND_FILL
	_side = UI.panel(UI.column([_head, _tabs, middle, footer], 11))
	put(_side, PRESET_RIGHT_WIDE)
	if country.get("practice"):
		coach = Coach.new(self)
		_side.get_child(0).add_child(coach)
		_side.get_child(0).move_child(coach, 0)
		for step in [["play", 1, "Let one hour pass"], ["forward", 4, "Let four hours pass"], ["fast", 24, "Let one day pass"]]:
			_top.time.add_child(TopBar.tool(step[0], step[2], coach.advance.bind(step[1]), "Speed%d" % step[1]))
		put(coach.frame, PRESET_TOP_LEFT)
	else:
		_top.time.add_child(Icons.icon("play", UI.TEAL, 18, "The clock is running. Players cannot pause this planet."))
	_menu_box = UI.panel(_menu)
	put(_menu_box, PRESET_TOP_LEFT, 10, HIGH + 4, 270, HIGH + 4)
	_menu_box.visible = false
	panel.add_child(UI.label("Loading…", "Muted"))
	for id in SECTIONS:
		_sections[id] = SECTIONS[id][1].new(self, SECTIONS[id][2], SECTIONS[id][3])
	section = _sections.overview
	section_name = "overview"
	_arrange()
	resized.connect(_arrange)
	focus_country()
	app.api.watch(country.planet_id, country.id)
	await refresh()
	if args.has("section") and is_inside_tree():
		open(args.section)


func _exit_tree() -> void:
	drop([panel, footer, plots, _top, _menu, _head, _tabs, _nav])


func _arrange() -> void:
	_wide = section.width()
	var wide: int = mini(_wide, int(size.x) - NAV - 24)
	_side.offset_left = -wide - 10
	_side.offset_right = -10
	_side.offset_top = HIGH + 10
	_side.offset_bottom = -10
	_map.inset = Vector4(NAV + 8, HIGH, wide + 20 if _side.visible else 0, 0)


## Close the panel to see the whole map, or show it again. The land stays where it is.
func show_side(on: bool) -> void:
	if on == _side.visible:
		return
	_side.visible = on
	if not on:
		section.leave()
	_arrange()
	_map.go_to(_map.in_view().get_center())
	fill()


## Show one of the country's towns; 0 is the capital.
func show_town(n: int) -> void:
	plots.here = clampi(n, 0, plots.towns.size() - 1)
	focus_country()


## The whole country, to choose land for a new town.
func show_land() -> void:
	_map.focus_on(int(country.slot), 0.95)


func focus_country() -> void:
	_map.focus_town(int(country.slot))


## Open an area of the screen, and one of its tabs if given.
func open(name: String, tab := "") -> void:
	if state.is_empty():
		return
	show_side(true)
	var next: RefCounted = _sections[name]
	if section != next:
		section.leave()
		section = next
		section_name = name
		_arrange()
		if section.width() < 700:
			plots.look(_map.in_view().get_center())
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
		if section_name == "building" and _side.visible:
			section.enter()
			fill()
		else:
			open("building")


## Show a building type: one that stands, or the place in the catalog to build it.
func open_type(type: String) -> void:
	for n in plots.places:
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


## Something has changed on the planet. Read only what it concerns.
func hear(about: Array) -> void:
	if "all" in about or "own" in about or state.is_empty():
		refresh("all" in about)
	elif section_name == "trade":  # orders of other countries
		section.renew()


func refresh(with_map := true) -> void:
	_asked += 1
	var mine := _asked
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
	if mine < _shown:
		return  # a later question was answered first
	_shown = mine
	data = reply.data
	_until = Time.get_unix_time_from_datetime_string(data.planet.next_update.left(19)) - Time.get_unix_time_from_datetime_string(data.planet.server_time.left(19)) + Time.get_ticks_msec() / 1000.0
	var first := state.is_empty()
	_show(more.data)
	_top.when.tooltip_text = "Planet time. One hour here takes %s. The numbers change once a planet hour." % hour_takes(data.planet)
	if first and _side.visible:
		focus_country()
	if not with_map:
		return
	var all: Dictionary = await app.api.fetch("planets/%s/charters" % country.planet_id)
	if all.ok and is_inside_tree():
		_map.show_countries(all.data.charters)


func _show(management: Dictionary) -> void:
	state = management
	plots.show_state(state)
	var typing := get_viewport().gui_get_focus_owner() as LineEdit
	if typing == null or not _side.is_ancestor_of(typing):  # a number half typed must not vanish
		fill()
	else:
		_fill_top()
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


## A click anywhere else closes the small menu.
func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and _menu_box and _menu_box.visible:
		if not _menu_box.get_global_rect().has_point(event.position) and not _top.country.get_global_rect().has_point(event.position):
			_menu_box.visible = false


func _process(_delta: float) -> void:
	if data.is_empty():
		return
	var left := _until - Time.get_ticks_msec() / 1000.0
	if data.planet.practice:
		_top.next.text = "You move the time ▸"
	elif data.planet.behind_minutes > 2:
		_top.next.text = "Catching up on missed hours"
	else:
		_top.next.text = "Updating now…" if left <= 0 else "Next update in %d min" % ceili(left / 60) if left > 90 else "Next update in %d s" % ceili(left)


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
	_fill_head()
	UI.clear(_nav)
	for id in SECTIONS:
		if SECTIONS[id][0]:
			var on: bool = _side.visible and (id == section_name or (id == "build" and section_name == "building"))
			_nav_button(id, SECTIONS[id][0], SECTIONS[id][4], open.bind(id), on, id == "autopilot" and state.autopilot.on)
	_nav_button("map", "Planetary map", "globe", app.go.bind("map", {"planet": {"id": country.planet_id, "name": country.planet}}))
	_nav_button("menu", "Main menu", "home", app.go.bind("menu"))
	app.place("%s  •  %s" % [data.country.name, SECTIONS[section_name][6] + ("" if section.tabs.size() < 2 else ", " + section.tab)])
	UI.clear(_tabs)
	_tabs.visible = section.tabs.size() > 1
	for tab in section.tabs:
		var b := UI.grow(UI.button(tab, func():
			section.tab = tab
			place.scroll_vertical = 0
			fill(), "TabOn" if tab == section.tab else "Tab"))
		b.name = tab
		b.icon = Icons.texture(TAB_ICONS[tab], 18)
		b.add_theme_constant_override("icon_max_width", 18)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_tabs.add_child(b)
	UI.clear(panel)
	UI.clear(footer)
	section.fill()
	footer.visible = footer.get_child_count() > 0
	await get_tree().process_frame
	if is_instance_valid(place):
		place.scroll_vertical = at


## One area on the left: a picture with its name below.
func _nav_button(id: String, text: String, icon: String, action: Callable, on := false, running := false) -> void:
	var name := UI.label(text, "Small")
	name.uppercase = true
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	name.add_theme_color_override("font_color", Color.WHITE if on else UI.TEXT)
	var picture := Icons.icon(icon, UI.TEAL if on or running else UI.CREAM, 28)
	var b := UI.tile(UI.column([picture, name], 3), action, "Nav_" + id.capitalize(), false, 63)
	b.theme_type_variation = "RailOn" if on else "RailOff"
	b.get_child(0).alignment = BoxContainer.ALIGNMENT_CENTER
	b.get_child(0).offset_left = 2
	b.get_child(0).offset_right = -2
	b.tooltip_text = "The autopilot is on" if running else ""
	_nav.add_child(b)


## What the open area is called, as on a letterhead.
func _fill_head() -> void:
	var s: Array = SECTIONS[section_name]
	UI.clear(_head)
	var words := UI.column([], 1)
	if section_name == "overview":
		_head.add_child(Flag.new(data.country.flag, 40))
		words.add_child(UI.label("%s  •  Capital: %s" % [data.country.name, data.country.capital], "Kicker"))
		words.add_child(UI.label(s[6], "Heading"))
	else:
		_head.add_child(Icons.icon(s[4], UI.GOLD, 34))
		words.add_child(UI.label(s[5], "Kicker"))
		words.add_child(UI.label(s[6], "Heading"))
	for l in words.get_children():
		l.clip_text = true
		l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_head.add_child(UI.grow(words))
	if section_name in ["profile", "messages", "building"]:
		var close := TopBar.tool("overview", "Back to the overview", open.bind("overview"), "Close")
		_head.add_child(close)
	_head.add_child(TopBar.tool("close", "Close this panel. A button on the left opens it again.", show_side.bind(false), "HidePanel", UI.CREAM))


func _fill_top() -> void:
	_top.fill(data, state.money_minor, state.stage)
	UI.clear(_top.tools)
	var count := unread()
	var bell := TopBar.tool("messages", "What happened lately", open.bind("messages"), "Nav_Messages", UI.AMBER if count else UI.CREAM)
	bell.text = str(count) if count else ""
	_top.tools.add_child(bell)
	UI.clear(_menu)
	for item in [["profile", "National profile", show_profile, "Nav_Profile"], ["rankings", "Rankings", open.bind("rankings"), "Menu_Rankings"],
			["globe", "Planetary map", app.go.bind("map", {"planet": {"id": country.planet_id, "name": country.planet}}), "Menu_Map"], ["home", "Main menu", app.go.bind("menu"), "Menu_Menu"]]:
		var b := UI.button(item[1], func():
			_menu_box.visible = false
			item[2].call(), "Quiet")
		b.name = item[3]
		b.icon = Icons.texture(item[0], 20)
		b.add_theme_constant_override("icon_max_width", 20)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_menu.add_child(b)
