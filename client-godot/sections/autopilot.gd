extends "res://sections/section.gd"
## 47 Offline automation: a fixed list of safe rules with limits and an end date

var view := {}
var draft := {}  # the settings on the screen, until they are saved
var changed := false


func enter() -> void:
	_load()


func renew() -> void:
	_load()


func leave() -> void:
	changed = false
	draft = {}


func _load() -> void:
	var reply: Dictionary = await home.app.api.fetch("countries/%s/autopilot" % home.country.id)
	if reply.ok and home.is_inside_tree() and home.section == self:
		view = reply.data
		if not changed:
			draft = view.duplicate(true)
		home.fill()


func _change(change: Callable) -> void:
	change.call()
	changed = true
	home.fill()


func fill() -> void:
	if view.is_empty() or draft.is_empty():
		note("Loading the rules…")
		return
	var on: bool = view.on
	add(UI.label("The autopilot is on" if on else "The autopilot is off", "Heading"))
	if on:
		pair("It stops by itself in", hours(view.hours_left) if view.hours_left < 48 else "%d days" % (int(view.hours_left) / 24), "", UI.WARN if view.hours_left < 24 else UI.TEXT)
	note("While you are away it follows the rules below, once an hour. It never goes above your limits, and it cannot borrow money, change taxes or sign contracts.")
	if draft.rules.is_empty() and draft.plan.is_empty():
		var help := UI.button("Fill in sensible rules for my country", func(): _change(func(): draft = view.suggestion.duplicate(true)))
		help.name = "Suggest"
		add(help)
	_rules("buy", "BUY WHAT RUNS LOW")
	_rules("sell", "SELL WHAT IS LEFT OVER")
	line()
	var pause := CheckBox.new()
	pause.name = "Pause"
	pause.text = "Pause factories that have no materials, and start them again later"
	pause.button_pressed = draft.pause_without_materials
	pause.toggled.connect(func(yes): _change(func(): draft.pause_without_materials = yes))
	add(pause)
	if view.get("paused"):
		note("Paused now: %s." % ", ".join(view.paused.map(func(b): return UI.words(b))))
	line()
	_plan()
	var save := UI.button(("Save and go on for %d days" if on else "Switch on for %d days") % view.days, func(): _save(true), "Primary")
	save.name = "AutopilotOn"
	save.disabled = draft.rules.is_empty() and draft.plan.is_empty() and not draft.pause_without_materials
	if on:
		var off := UI.button("Switch off", func(): _save(false))
		off.name = "AutopilotOff"
		home.footer.add_child(UI.row([UI.grow(save), off]))
	else:
		home.footer.add_child(save)


func _save(on: bool) -> void:
	var rules: Array = draft.rules.map(func(r): return {"kind": r.kind, "resource": r.resource, "price_minor": int(r.price_minor), "low_lots": r.low_lots,
		"high_lots": r.get("high_lots", 0), "cap_minor": int(r.get("cap_minor", 0)), "payer": r.get("payer", "companies"), "reserve": r.get("reserve", false)})
	var plan: Array = draft.plan.map(func(s): return {"type": s.type, "from_level": int(s.from_level), "max_price_minor": int(s.max_price_minor)})
	changed = false
	if await home.act(HTTPClient.METHOD_PUT, "autopilot", {"on": on, "rules": rules, "pause_without_materials": draft.pause_without_materials, "plan": plan, "plan_cap_minor": int(draft.plan_cap_minor)}):
		home.app.say("The autopilot is on for %d days." % view.days if on else "The autopilot is off. Its open orders are cancelled.")
	else:
		changed = true


func _box(name: String, value: float, least: float, most: float, set_to: Callable) -> SpinBox:
	var box := SpinBox.new()
	box.name = name
	box.min_value = least
	box.max_value = most
	box.step = 1
	box.value = value
	box.custom_minimum_size.x = 118
	box.value_changed.connect(func(v):
		set_to.call(v)
		changed = true)
	return box


func _rules(kind: String, name: String) -> void:
	var mine: Array = draft.rules.filter(func(r): return r.kind == kind)
	var goods: Array = home.state.stock.keys()
	if not "consumer_goods" in goods:
		goods.append("consumer_goods")
	line()
	var more := OptionButton.new()
	more.name = "Add_" + kind
	more.add_item("Add a good…")
	for g in goods:
		if not mine.any(func(r): return r.resource == g):
			more.add_item(UI.words(g))
			more.set_item_metadata(more.item_count - 1, g)
	more.item_selected.connect(func(n): _change(func(): draft.rules.append(_new(kind, more.get_item_metadata(n)))))
	more.disabled = draft.rules.size() >= view.most_rules
	add(UI.row([UI.grow(UI.label(name, "Section")), more]))
	if mine.is_empty():
		note("No rules yet.")
	for r in mine:
		_rule(r)


func _new(kind: String, good: String) -> Dictionary:
	for r in view.suggestion.rules:
		if r.kind == kind and r.resource == good:
			return r.duplicate()
	var price := 100000.0
	for x in home.state.reserve:
		if x.resource == good:
			price = roundf(x.price_minor / 150) * 100 / 100
	price = roundf(price / 100) * 100
	if kind == "sell":
		return {"kind": kind, "resource": good, "price_minor": price, "low_lots": 100.0, "problem": null}
	return {"kind": kind, "resource": good, "price_minor": price, "low_lots": 10.0, "high_lots": 30.0, "cap_minor": price * 40, "payer": "companies", "reserve": false, "spent_minor": 0, "problem": null}


func _rule(r: Dictionary) -> void:
	var out := UI.button("Remove", func(): _change(func(): draft.rules.erase(r)), "Quiet")
	out.name = "Remove_%s_%s" % [r.kind, r.resource]
	var have: float = home.state.stock.get(r.resource, {}).get("have_lots", 0.0)
	var parts: Array = [UI.row([UI.grow(UI.label(UI.words(r.resource), "Strong")), UI.label("You have %s" % lots(have), "Muted"), out])]
	var grid := GridContainer.new()
	grid.columns = 4
	grid.add_theme_constant_override("h_separation", 10)
	var fields: Array
	if r.kind == "buy":
		fields = [["When below (lots)", "low_lots", 1.0, view.storage_lots], ["Fill up to (lots)", "high_lots", 1.0, view.storage_lots],
			["Highest price (C a lot)", "price_minor", 100.0, 1e8], ["Highest spending (C a day)", "cap_minor", 100.0, 1e9]]
	else:
		fields = [["Always keep (lots)", "low_lots", 1.0, view.storage_lots], ["Lowest price (C a lot)", "price_minor", 100.0, 1e8]]
	for f in fields:
		grid.add_child(UI.grow(UI.label(f[0], "Muted")))
		grid.add_child(_box("%s_%s_%s" % [r.kind, r.resource, f[1]], r[f[1]] / f[2], 0, f[3], func(v): r[f[1]] = v * f[2]))
	parts.append(grid)
	if r.kind == "buy":
		var reserve := CheckBox.new()
		reserve.text = "Use my share of the planetary reserve if nobody sells"
		reserve.button_pressed = r.reserve
		reserve.toggled.connect(func(yes):
			r.reserve = yes
			changed = true)
		var payer := OptionButton.new()
		for p in ["Companies pay", "Treasury pays"]:
			payer.add_item(p)
		payer.select(1 if r.payer == "treasury" else 0)
		payer.item_selected.connect(func(n):
			r.payer = ["companies", "treasury"][n]
			changed = true)
		parts.append(UI.row([UI.grow(reserve), payer]))
		if view.on and r.get("spent_minor"):
			parts.append(UI.label("Spent or set aside today: %s." % UI.money(r.spent_minor), "Muted"))
	if view.on and r.problem != null:
		parts.append(UI.label("Waiting: %s." % r.problem, "Warn", true))
	add(UI.panel(UI.column(parts, 6), "Card"))


func _plan() -> void:
	var more := OptionButton.new()
	more.name = "Add_building"
	more.add_item("Add a building…")
	for o in home.state.catalog:
		if o.locked == null:
			more.add_item("%s, %s" % [UI.words(o.type), UI.short_money(o.price_minor)])
			more.set_item_metadata(more.item_count - 1, o)
	more.item_selected.connect(func(n): _change(func():
		var o: Dictionary = more.get_item_metadata(n)
		draft.plan.append({"type": o.type, "from_level": -1, "max_price_minor": ceilf(o.price_minor * 1.1), "problem": null})
		draft.plan_cap_minor = maxf(draft.plan_cap_minor, ceilf(o.price_minor * 1.1))))
	more.disabled = draft.plan.size() >= view.most_steps
	add(UI.row([UI.grow(UI.label("BUILD IN THIS ORDER", "Section")), more]))
	if draft.plan.is_empty():
		note("Nothing planned. Materials must be in storage before a project can start.")
		return
	for n in draft.plan.size():
		var s: Dictionary = draft.plan[n]
		var out := UI.button("Remove", func(): _change(func(): draft.plan.remove_at(n)), "Quiet")
		var parts: Array = [UI.row([UI.grow(UI.label("%d. %s" % [n + 1, UI.words(s.type)], "Strong")), UI.label("At most", "Muted"),
			_box("plan_%d" % n, s.max_price_minor / 100, 1, 1e9, func(v): s.max_price_minor = v * 100), out])]
		if view.on and s.problem != null:
			parts.append(UI.label("Waiting: %s." % s.problem, "Warn", true))
		add(UI.panel(UI.column(parts, 4), "Card"))
	add(UI.row([UI.grow(UI.label("Highest spending on new projects (C a day)", "Muted")), _box("plan_cap", draft.plan_cap_minor / 100, 0, 1e9, func(v): draft.plan_cap_minor = v * 100)]))
