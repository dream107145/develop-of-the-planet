extends "res://sections/section.gd"
## 12 Building catalog, 13 Placement and 14 Construction progress

const GROUPS := {
	"HOMES AND SERVICES": ["housing_district", "clinic", "education_center"],
	"FOOD, WATER AND POWER": ["farm", "water_plant", "renewable_power"],
	"STORAGE AND TRANSPORT": ["warehouse", "transport_terminal"],
	"MINING AND TIMBER": ["timber_mill", "quarry", "iron_mine", "fuel_works"],
	"INDUSTRY": ["steel_mill", "cement_mill", "medicine_lab", "consumer_workshop", "machine_factory"]}
var chosen := ""  # building type being placed
var plot := -1
var preview := {}
var founding := false  # choosing land for a new town
var _sure := -1  # the project whose cancel button was pressed once
var _asked := 0


func leave() -> void:
	chosen = ""
	founding = false
	home.plots.found(false)
	preview = {}
	_sure = -1
	home.plots.choose(-1)


func fill() -> void:
	if tab == "Projects":
		home.plots.choose(-1)
		_projects()
	elif founding:
		_founding()
	elif chosen:
		_placement()
	else:
		_catalog()


func _catalog() -> void:
	var s: Dictionary = home.state
	pair("Plots in use", "%d of %d" % [s.plots.used, s.plots.total], "Above %d plots, each one costs the treasury 1,000 C a day." % s.plots.without_extra_cost)
	if not s.projects.is_empty():
		pair("Work in the queue", "%d of %d hours" % [s.queue_hours.used, s.queue_hours.limit])
	_towns()
	var offers := {}
	for o in s.catalog:
		offers[o.type] = o
	for group in GROUPS:
		line()
		title(group)
		var grid := GridContainer.new()
		grid.columns = 2
		for gap in ["h_separation", "v_separation"]:
			grid.add_theme_constant_override(gap, 10)
		for id in GROUPS[group]:
			grid.add_child(_offer(offers[id]))
		if grid.get_child_count() % 2:  # an odd one keeps its size
			grid.add_child(UI.grow(Control.new()))
		add(grid)


func _towns() -> void:
	var offer: Dictionary = home.state.new_town
	line()
	title("TOWNS", "%d of %d new towns" % [offer.have, offer.most])
	if home.plots.towns.size() > 1:
		for n in home.plots.towns.size():
			var show := UI.button("Show", func(): home.show_town(n))
			show.name = "Town%d" % n
			add(UI.row([Building.new("town", 0, 56), UI.grow(UI.label("Capital" if n == 0 else home.plots.names[n], "Strong")), show], 10))
	if offer.have < offer.most:
		var go := UI.button("Found a new town for %s, %s" % [UI.short_money(offer.price_minor), hours(offer.hours)], _begin_town)
		go.name = "NewTown"
		go.tooltip_text = "Build by the sea, in the hills or near a deposit. A new town has up to %d building places." % offer.places
		add(go)


func _begin_town() -> void:
	founding = true
	preview = {}
	home.plots.found(true)
	home.show_land()
	home.fill()


## The player clicked on the land.
func choose_site(at: Vector2) -> void:
	if not founding:
		return
	var site: Vector2 = home.plots.on_grid(at)
	home.plots.found(true, site)
	preview = {}
	var why: String = home.plots.refuses(site)
	if why:
		preview = {"refused": why}
		home.fill()
		return
	home.fill()
	_asked += 1
	var mine := _asked
	var reply: Dictionary = await home.app.api.post("countries/%s/towns/preview" % home.country.id, {"x": int(site.x), "y": int(site.y)})
	if mine != _asked or not home.is_inside_tree() or not founding:
		return
	if reply.ok:
		preview = reply.data
	else:
		home.app.say(reply.message)
	home.fill()


func _end_town() -> void:
	founding = false
	preview = {}
	home.plots.found(false)
	home.focus_country()
	home.fill()


func _founding() -> void:
	var back := UI.button("‹ All buildings", _end_town, "Quiet")
	back.name = "Back"
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	add(back)
	add(UI.row([Building.new("town", 0, 110), UI.grow(UI.column([UI.label("New town", "Heading"), UI.label("A town square with streets, up to %d building places and a road to your capital." % home.state.new_town.places, "", true)], 2))], 14))
	note("Click your land on the map. The red circles are too close to another town. You can zoom and drag the map first.")
	line()
	if home.plots.site == Vector2.INF:
		return
	if preview.has("refused"):
		home.footer.add_child(UI.label("✗ " + preview.refused, "Error", true))
		return
	if preview.is_empty():
		note("Asking for the price…")
		return
	price(preview)
	note("Each further town costs more. The limit of %d buildings counts for the whole country, and a building makes the same in every town." % home.state.plots.total)
	var go := UI.button("Found the town for " + UI.money(preview.price_minor), func():
		var body := {"x": preview.x, "y": preview.y, "max_price_minor": preview.price_minor}
		var done: bool = await home.act(HTTPClient.METHOD_POST, "towns", body)
		if done:
			home.app.say("Work on the new town has started.")
			founding = false
			preview = {}
			home.plots.found(false)
			home.open("build", "Projects")
		elif founding:
			choose_site(home.plots.site), "Primary")
	go.name = "Confirm"
	action(go, preview)


func _offer(o: Dictionary) -> Control:
	var name := UI.label(UI.words(o.type), "Strong")
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var words := UI.column([name], 1)
	if o.locked:
		var why := UI.label(o.locked, "Small", true)
		why.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		words.add_child(why)
	else:
		var price := UI.row([Icons.icon("coins", UI.AMBER, 16), UI.label(UI.short_money(o.price_minor), "Small"), Icons.icon("clock", UI.MUTED, 16), UI.label(hours(o.hours), "Small")], 6)
		price.alignment = BoxContainer.ALIGNMENT_CENTER
		words.add_child(price)
	var picture := Building.new(o.type, 0, 84)
	picture.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	var inside := UI.column([picture, words], 2)
	inside.alignment = BoxContainer.ALIGNMENT_CENTER
	var b := UI.tile(inside, func(): pick(o.type), "Pick_" + o.type, false, 142)
	b.disabled = o.locked != null
	b.tooltip_text = WHAT[o.type]
	if o.locked:
		inside.modulate.a = 0.6
	if o.have:
		var have := UI.chip("%d built" % o.have, UI.TEAL)
		have.mouse_filter = Control.MOUSE_FILTER_IGNORE
		b.add_child(have)
		have.position = Vector2(8, 8)
	return UI.grow(b)


func pick(type: String) -> void:
	chosen = type
	founding = false
	home.plots.found(false)
	preview = {}
	place(home.plots.first_free())
	home.focus_country()


## The player chose a plot, on the map or with the button.
func place(n: int) -> void:
	if not chosen or home.plots.spot(n):
		return
	plot = n
	home.plots.choose(n, chosen)
	home.fill()
	_ask()


func _ask() -> void:
	_asked += 1
	var mine := _asked
	var reply: Dictionary = await home.app.api.post("countries/%s/construction/preview" % home.country.id, {"type": chosen, "plot": plot if plot >= 0 else null})
	if mine != _asked or not home.is_inside_tree() or not chosen:
		return
	if reply.ok:
		preview = reply.data
	else:
		home.app.say(reply.message)
	home.fill()


func _back() -> void:
	chosen = ""
	preview = {}
	home.plots.choose(-1)
	home.fill()


func _placement() -> void:
	var back := UI.button("‹ All buildings", _back, "Quiet")
	back.name = "Back"
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	add(back)
	add(UI.row([Building.new(chosen, 0, 110), UI.grow(UI.column([UI.label(UI.words(chosen), "Heading"), UI.label(WHAT[chosen], "", true)], 2))], 14))
	var next := UI.button("Next free plot", func(): place(home.plots.first_free(plot)))
	next.name = "NextPlot"
	add(UI.row([UI.grow(UI.label("%s. Click another free plot on the map to move it." % home.plots.title(plot) if plot >= 0 else "There is no free plot.", "Muted", true)), next]))
	line()
	if preview.is_empty():
		note("Asking for the price…")
		return
	bill(preview)
	var go := UI.button("Build for " + UI.money(preview.price_minor), func():
		var done: bool = await home.act(HTTPClient.METHOD_POST, "projects", {"type": chosen, "plot": plot, "max_price_minor": preview.price_minor})
		if done:
			home.app.say("Building has started. The numbers follow at the next hourly update.")
			_back()
			home.open("build", "Projects")
		elif chosen:
			_ask(), "Primary")
	go.name = "Confirm"
	action(go, preview)


## Price, payer, materials, time and running costs of one project, for new buildings and upgrades alike.
func bill(p: Dictionary) -> void:
	price(p)
	title("EVERY DAY, AT FULL STAFF", "More than now" if p.from_level >= 0 else "")
	var d: Dictionary = p.per_day
	if not d.outputs_lots.is_empty():
		pair("Makes", goods(d.outputs_lots), "", UI.GOOD)
	for id in d.capacity:
		pair({"beds": "Homes for", "storage_lots": "Storage", "handling_lots": "Deliveries", "health_coverage": "Care for", "education_coverage": "Lessons for"}[id],
			"+%s %s" % [UI.number(d.capacity[id]), "lots" if id.ends_with("lots") else "people"], "", UI.GOOD)
	if not d.inputs_lots.is_empty() or not d.deposits_lots.is_empty():
		note("Uses " + goods(d.inputs_lots.merged(d.deposits_lots)) + ".")
	pair("Workers", UI.number(p.workers))
	pair("Wages and upkeep", UI.money(d.wages_minor + d.upkeep_minor))


func price(p: Dictionary) -> void:
	title("COST")
	pair("Price, with materials and work", UI.money(p.price_minor))
	pair("Paid by", "%s (have %s)" % [UI.words(p.payer), UI.short_money(p.payer_has_minor)], "Companies pay for commercial buildings, the treasury for clinics and schools.")
	pair("Building time", hours(p.hours))
	if p.ready_in_hours != null and p.ready_in_hours > p.hours:
		pair("Ready in", hours(p.ready_in_hours), "Other projects and the number of free workers decide when it starts.")
	title("MATERIALS", "Taken from storage")
	for m in p.materials:
		var enough: bool = m.have_lots >= m.need_lots
		pair(UI.words(m.resource), "%s %s, have %s" % ["✓" if enough else "✗", lots(m.need_lots), UI.number(m.have_lots)], "", UI.TEXT if enough else UI.BAD)


## The confirming button, with the reason if it cannot be used.
func action(go: Button, p: Dictionary) -> void:
	if p.problem != null:
		go.disabled = true
		home.footer.add_child(UI.label("✗ " + p.problem.message, "Error", true))
	home.footer.add_child(go)


func _projects() -> void:
	var s: Dictionary = home.state
	pair("Work in the queue", "%d of %d hours" % [s.queue_hours.used, s.queue_hours.limit])
	pair("Builders at work", UI.number(s.people.builders), "Each project needs 1,000 free workers.")
	line()
	if s.projects.is_empty():
		note("Nothing is being built. Choose a building in the catalog, or a building on the map to upgrade it.")
	for p in s.projects:
		var id := int(p.id)
		var sure: bool = _sure == id
		var stop := UI.button("Yes, cancel. Get back %s" % UI.money(p.refund_minor) if sure else "Cancel…", func():
			if not sure:
				_sure = id
				home.fill()
				return
			_sure = -1
			if await home.act(HTTPClient.METHOD_POST, "projects/%d/cancel" % id):
				home.app.say("The project was cancelled. Money and materials not used yet were returned."))
		stop.name = "Cancel%d" % id
		var what := "New town" if p.type == "town" else UI.words(p.type) if p.from_level < 0 else "%s: upgrade to level %d" % [UI.words(p.type), p.from_level + 2]
		var when := "Waiting for free workers" if p.ready_in_hours == null else "Ready in %s" % hours(p.ready_in_hours)
		add(UI.panel(UI.row([Building.new(p.type, maxi(0, p.from_level)), UI.grow(UI.column([
			UI.label(what, "Strong"), UI.row([Meter.new(100.0 * p.hours_done / p.hours, UI.TEAL), UI.label("%d of %s" % [p.hours_done, hours(p.hours)], "Muted")]),
			UI.label("%s. Spent %s of %s by %s." % [when, UI.short_money(p.spent_minor), UI.short_money(p.price_minor), p.payer if p.payer == "companies" else "the treasury"], "Muted", true), stop], 6))], 12), "Card"))
	note("Projects move forward at every hourly update, also while you are away.")
