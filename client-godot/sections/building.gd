extends "res://sections/build.gd"
## 15 Building operations: one building on the map, with the controls of its type

var type := ""
var level := 0
var _upgrade := {}


func leave() -> void:
	home.plots.choose(-1)
	_upgrade = {}


## Returns whether that plot has something to show here.
func show_plot(n: int) -> bool:
	var spot: Dictionary = home.plots.spot(n)
	if spot.is_empty() or spot.level < 0:
		return false
	plot = n
	type = spot.type
	level = int(spot.level)
	_upgrade = {}
	return true


func enter() -> void:
	home.plots.choose(plot)
	_ask_upgrade()


func _ask_upgrade() -> void:
	if level >= 2 or home.plots.spot(plot).get("project") != null:
		return
	_asked += 1
	var mine := _asked
	var reply: Dictionary = await home.app.api.post("countries/%s/construction/preview" % home.country.id, {"type": type, "from_level": level, "plot": plot})
	if mine == _asked and home.is_inside_tree() and reply.ok and home.section == self:
		_upgrade = reply.data
		home.fill()


func fill() -> void:
	var spot: Dictionary = home.plots.spot(plot)
	if spot.is_empty() or spot.level < 0:
		note("Choose a building on the map.")
		return
	if int(spot.level) != level:  # an upgrade finished while the player was watching
		level = int(spot.level)
		_upgrade = {}
		_ask_upgrade()
	var b: Dictionary = home.building(type)
	add(UI.row([Building.new(type, level, 110), UI.grow(UI.column([UI.label(UI.words(type), "Heading"), UI.label("Level %d, on %s" % [level + 1, home.plots.title(plot).replace("Plot", "plot")], "Strong"), UI.label(WHAT[type], "Muted", true)], 2))], 14))
	line()
	title("ALL %d OF THIS TYPE" % b.count if b.count > 1 else "NOW")
	var name := UI.label("Running")
	name.custom_minimum_size.x = 90
	add(UI.row([name, Meter.new(b.running_percent), UI.label(share(b.running_percent), "Strong")]))
	for limit in b.limits:
		note("▲ " + limit.text, "Warn")
	pair("Workers", "%s of %s" % [UI.number(b.posts.filled), UI.number(b.posts.full)])
	pair("Wages and upkeep a day", UI.money(b.wages_minor_per_day + b.upkeep_minor_per_day), "Paid by the " + b.owner if b.owner == "treasury" else "Paid by companies")
	pair("Condition", share(b.condition_percent), "Falls when upkeep is not paid.", UI.TEXT if b.condition_percent >= 95 else UI.WARN)
	if b.quality_percent != 100:
		pair("Quality of the land", share(b.quality_percent), "More or less output than the standard, because of your location.")
	if not b.outputs_lots.is_empty():
		pair("Makes a day", goods(b.outputs_lots), "", UI.GOOD)
	for id in b.capacity:
		pair({"beds": "Homes for", "storage_lots": "Storage", "handling_lots": "Deliveries a day", "health_coverage": "Cares for", "education_coverage": "Teaches"}[id],
			UI.number(b.capacity[id]) + (" lots" if id.ends_with("lots") else " people"), "", UI.GOOD)
	for id in b.full_inputs_lots:
		pair("Uses " + id.replace("_", " "), "%s of %s" % [UI.number(b.inputs_lots[id], 1), lots(b.full_inputs_lots[id])], "What it uses now, and what it would use at full staff.")
	line()
	staffing(b)
	line()
	if spot.project != null:
		title("UPGRADE")
		note("The upgrade to level %d is being built. Meanwhile this building runs at 80%%." % (level + 2), "")
		return
	if level >= 2:
		title("UPGRADE")
		note("This is the highest level.")
		return
	title("UPGRADE TO LEVEL %d" % (level + 2), "This building only")
	if _upgrade.is_empty():
		note("Asking for the price…")
		return
	if _upgrade.stage_needed > home.state.stage:
		note("Upgrades to level %d open at civilization stage %d. You are at stage %d." % [level + 2, _upgrade.stage_needed, home.state.stage])
		return
	bill(_upgrade)
	var go := UI.button("Upgrade for " + UI.money(_upgrade.price_minor), func():
		if await home.act(HTTPClient.METHOD_POST, "projects", {"type": type, "from_level": level, "plot": plot, "max_price_minor": _upgrade.price_minor}):
			home.app.say("The upgrade has started. The building keeps running at 80%.")
		_ask_upgrade(), "Primary")
	go.name = "Upgrade"
	action(go, _upgrade)


func staffing(b: Dictionary) -> void:
	title("STAFFING", "For all buildings of this type")
	var options := UI.row([], 6)
	for percent in [0, 25, 50, 75, 100]:
		var on: bool = absf(b.target_percent - percent) < 0.5
		var option := UI.grow(UI.button("%d%%" % percent, func():
			if not on:
				await home.act(HTTPClient.METHOD_PUT, "staffing/" + b.type, {"percent": percent}), "Chosen" if on else "Button"))
		option.name = "Staff%d" % percent
		options.add_child(option)
	add(options)
	note("Fewer workers make less, use less and cost less. Essential buildings are best left at 100%.")
