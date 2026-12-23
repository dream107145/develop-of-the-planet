extends "res://sections/section.gd"
## 16 National economy, 17 Production chains, 18 Resource inventory, 21 Government finance

const Chains := preload("res://view/chains.gd")
const NAMES := {  # what a payment is called: [when money comes in, when it goes out]
	"activation": ["Starting money", ""],
	"payroll": ["", "Wages"],
	"wages": ["Pay for work", "Upkeep of buildings"],
	"income tax": ["Income tax", "Income tax"],
	"household purchases": ["Sales to households", "Food, housing and shopping"],
	"public contract": ["Government contract", "Administration contract"],
	"public purchase": ["Medicine sold to clinics", "Medicine for clinics"],
	"project escrow": ["", "New building projects"],
	"project refund": ["Returned from cancelled projects", ""],
	"project materials": ["Materials used in projects", ""],
	"profit tax": ["Tax on profits", "Tax on profits"],
	"dividend": ["Profits paid out by companies", "Profits paid to owners"],
	"interest": ["", "Interest on debt"],
	"repayment": ["", "Debt paid back"],
	"order escrow": ["", "Goods bought abroad"],
	"refund": ["Returned from orders", ""],
	"contract deposit": ["", "Deposits for contracts"],
	"contract payment": ["", "Set aside for contract deliveries"],
	"contract penalty": ["Paid to you for missed deliveries", ""],
	"contract refund": ["Returned from contracts", ""],
	"sale": ["Goods sold abroad and transport", ""]}
const COLUMNS := [["Resource", 150], ["In storage", 82], ["Made / day", 82], ["Used / day", 82], ["Net", 74], ["Lasts", 92], ["Reserve share", 96], ["", 62], ["", 84]]
var book := {}  # the ledger
var day := 0  # 0 is today, 1 yesterday
var buying := ""
var amount := 0.0
var payer := "companies"
var credit := false
var offer := {}
var _asked := 0


func enter() -> void:
	_load()


func renew() -> void:
	_load()
	if buying:
		_ask()


func leave() -> void:
	buying = ""
	offer = {}


func _load() -> void:
	var reply: Dictionary = await home.app.api.fetch("countries/%s/ledger" % home.country.id)
	if reply.ok and home.is_inside_tree() and home.section == self:
		book = reply.data
		home.fill()


func fill() -> void:
	match tab:
		"Accounts":
			_accounts()
		"Budget":
			_budget()
		"Production":
			_production()
		"Stock":
			_buy() if buying else _stock()


static func payment(memo: String, minor: float) -> String:
	var names: Array = NAMES.get(memo, ["", ""])
	var text: String = names[0 if minor > 0 else 1]
	return text if text else UI.words(memo)


func _day_choice() -> void:
	var count: int = book.accounts.treasury.size()
	day = clampi(day, 0, count - 1)
	var at := int(book.today) - day
	var back := UI.button("‹ Day before", func():
		day += 1
		home.fill())
	back.name = "DayBefore"
	back.disabled = day >= count - 1
	var next := UI.button("Day after ›", func():
		day -= 1
		home.fill())
	next.disabled = day == 0
	var name := UI.label("Day %d%s" % [at, ", so far" if day == 0 else ""], "Big")
	name.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add(UI.row([back, UI.grow(name), next]))


func _accounts() -> void:
	var m: Dictionary = home.state.money_minor
	add(UI.row([UI.stat("National treasury", UI.short_money(m.treasury), "Public money", UI.MUTED, Icons.icon("coins", UI.AMBER, 26)), UI.stat("Companies", UI.short_money(m.companies), "Wages, materials, factories", UI.MUTED, Icons.icon("factory", UI.BLUE, 26)),
		UI.stat("Households", UI.short_money(m.households), "People's savings", UI.MUTED, Icons.icon("people", UI.BLUE, 26)), UI.stat("Public debt", UI.short_money(m.public_debt), "Debt free" if not m.public_debt else "Paid back by itself", UI.GOOD if not m.public_debt else UI.WARN, Icons.icon("policies", UI.GOLD, 26))], 10))
	if book.is_empty():
		note("Loading the accounts…")
		return
	_day_choice()
	var columns := UI.row([], 12)
	for part in [["treasury", "Treasury"], ["companies", "Companies"], ["households", "Households"]]:
		var list := UI.column([UI.label(part[1], "Heading")], 6)
		var days: Array = book.accounts[part[0]]
		if day < days.size():
			_day(list, days[day])
		columns.add_child(UI.grow(UI.panel(list, "Card")))
	for c in columns.get_children():
		c.custom_minimum_size.x = 240
	add(columns)
	if home.state.money_minor.projects:
		pair("Set aside for projects under way", UI.money(home.state.money_minor.projects), "Paid when a project starts and spent as it is built.")
	note("Every payment between accounts is shown. Start, payments and end always add up.")


func _day(list: Control, d: Dictionary) -> void:
	list.add_child(_amount("At the start", d.opening_minor, false))
	list.add_child(HSeparator.new())
	for l in d.lines:
		list.add_child(_amount(payment(l["for"], l.minor), l.minor, true))
	list.add_child(HSeparator.new())
	list.add_child(_amount("Now" if day == 0 else "At the end", d.closing_minor, false, "Strong"))


func _amount(name: String, minor: float, signed: bool, kind := "Muted") -> Control:
	var value := UI.label(("+" if signed and minor > 0 else "") + UI.number(minor / 100.0), "Strong")
	if signed:
		value.add_theme_color_override("font_color", UI.GOOD if minor > 0 else UI.TEXT)
	return UI.row([UI.label(name, kind, true), value], 6)


func _budget() -> void:
	var s: Dictionary = home.state
	var days: Array = home.data.days
	pair("Treasury", UI.money(s.money_minor.treasury))
	if days.is_empty() or book.is_empty():
		note("The first daily budget appears at the end of the first full day.")
	else:
		var last: Dictionary = days[-1]
		var change: float = last.treasury_change_minor
		if change < 0:
			pair("The money lasts for", "%s days" % UI.number(s.money_minor.treasury / -change), "At yesterday's income and spending.", UI.WARN if s.money_minor.treasury / -change < 30 else UI.TEXT)
		else:
			pair("The money lasts for", "No limit: income covers spending", "", UI.GOOD)
		day = clampi(day, 0, book.accounts.treasury.size() - 1)
		_day_choice()
		var lines: Array = book.accounts.treasury[day].lines
		var both := UI.row([], 12)
		for sign in [1, -1]:
			var list := UI.column([UI.label("INCOME" if sign > 0 else "SPENDING", "Section")], 6)
			var sum := 0.0
			for l in lines:
				if l.minor * sign > 0:
					sum += absf(l.minor)
					list.add_child(_amount(payment(l["for"], l.minor), absf(l.minor), false))
			list.add_child(HSeparator.new())
			list.add_child(_amount("Together", sum, false, "Strong"))
			both.add_child(UI.grow(UI.panel(list, "Card")))
		add(both)
		if days.size() >= 2:
			title("TREASURY BY DAY")
			add(LineChart.new(days.map(func(d): return d.day), days.map(func(d): return d.treasury_minor), UI.short_money))
	line()
	pair("Income tax", share(s.policies.income_tax.percent))
	pair("Public debt", UI.money(s.credit.debt_minor), "", UI.WARN if s.credit.debt_minor else UI.TEXT)
	pair("Plots without extra cost", "%d of %d used" % [mini(s.plots.used, s.plots.without_extra_cost), s.plots.without_extra_cost], "Every plot above this costs the treasury 1,000 C a day.")


func _production() -> void:
	note("Who supplies whom. Red: that good has run out. Amber: it lasts less than 10 days. Click a building for details.")
	var chains := Chains.new(home.state)
	chains.opened.connect(home.open_type)
	add(chains)
	title("DEPOSITS IN THE GROUND")
	for id in home.state.deposits_lots:
		add(UI.row([Deposit.new(id), UI.grow(UI.label(UI.words(id))), UI.label(lots(home.state.deposits_lots[id]), "Strong")]))
	for id in ["forest", "iron", "stone", "fuel"]:
		if not home.state.deposits_lots.has(id):
			note("Your country has no %s deposit. That good must come from the market or the planetary reserve." % id)


func _stock() -> void:
	var s: Dictionary = home.state
	var used: float = s.storage_lots.used
	add(UI.row([UI.label("Storage"), Meter.new(100 * used / s.storage_lots.capacity, UI.TEAL), UI.label("%s of %s lots" % [UI.number(used), UI.number(s.storage_lots.capacity)], "Strong")]))
	for a in s.arriving:
		note("On the way: %s of %s, arriving in %d minutes." % [lots(a.lots), a.resource.replace("_", " "), a.in_minutes], "")
	line()
	var left := {}
	for r in s.reserve:
		left[r.resource] = r
	var head := UI.row([], 10)
	for n in COLUMNS.size():
		var h := UI.label(COLUMNS[n][0], "Small")
		h.uppercase = true
		h.custom_minimum_size.x = COLUMNS[n][1]
		head.add_child(UI.grow(h) if n == 0 else h)
	add(UI.panel(head, "Card"))
	for id in s.stock:
		var g: Dictionary = s.stock[id]
		var color := UI.TEXT
		if g.days_left != null:
			color = UI.BAD if g.days_left < 3 else UI.WARN if g.days_left < 10 else UI.TEXT
		var net: float = g.made_lots - g.used_lots
		var cells := [good_name(id), UI.label(UI.number(g.have_lots, 0 if g.have_lots >= 100 else 1), "Strong"), UI.label("+" + UI.number(g.made_lots, 1) if g.made_lots else "–"),
			UI.label("−" + UI.number(g.used_lots, 1) if g.used_lots else "–"), UI.label(("+" if net > 0 else "") + UI.number(net, 1) if net else "–", "Strong"),
			UI.label("Enough" if g.days_left == null else "%s days" % UI.number(g.days_left, 1), "Strong"),
			UI.label(UI.number(left[id].left_lots, 0 if left[id].left_lots == roundf(left[id].left_lots) else 1) if left.has(id) else "–")]
		cells[4].add_theme_color_override("font_color", UI.GOOD if net > 0 else UI.BAD if net < 0 else UI.TEXT)
		cells[5].add_theme_color_override("font_color", color)
		var b := UI.button("Buy…", start_buying.bind(id))
		b.name = "Buy_" + id
		b.tooltip_text = "From the planetary reserve"
		if not left.has(id) or left[id].left_lots <= 0:
			b.disabled = true
			b.tooltip_text = "The planetary reserve has none left for you"
		cells.append(b)
		var trade := UI.button("Market…", func(): home.trade(id))
		trade.name = "Market_" + id
		cells.append(trade)
		var row := UI.row([], 10)
		for n in cells.size():
			cells[n].custom_minimum_size.x = COLUMNS[n][1]
			row.add_child(UI.grow(cells[n]) if n == 0 else cells[n])
		var box := UI.panel(row, "Card")
		if color != UI.TEXT:
			box.add_theme_stylebox_override("panel", UI.frame(Color(color, 0.17), Color(color, 0.07), Color(color, 0.55), 7, 5))
		else:
			box.add_theme_stylebox_override("panel", UI.frame(Color("17344cc0"), Color("0f273bc0"), Color("2f5268"), 7, 5))
		add(box)
	note("One lot of food feeds 1,000 people for a day. The planetary reserve sells every country the same limited share, once, at 1.5 times the normal price.")


## Also used by the recovery screen, which starts with the treasury as payer.
func start_buying(id: String, by := "companies", on_credit := false) -> void:
	buying = id
	tab = "Stock"
	payer = by
	credit = on_credit
	offer = {}
	amount = minf(10, _left())
	home.fill()
	_ask()


func _left() -> float:
	for r in home.state.reserve:
		if r.resource == buying:
			return r.left_lots
	return 0.0


func _ask() -> void:
	_asked += 1
	var mine := _asked
	amount = minf(amount, _left())
	if amount <= 0:
		buying = ""
		home.fill()
		return
	var reply: Dictionary = await home.app.api.post("countries/%s/purchases/preview" % home.country.id, _order())
	if mine != _asked or not home.is_inside_tree() or home.section != self or not buying:
		return
	if reply.ok:
		offer = reply.data
		home.fill()
	else:
		home.app.say(reply.message)


func _order() -> Dictionary:
	return {"resource": buying, "lots": amount, "payer": payer, "credit": credit}


func _change(change: Callable) -> void:
	change.call()
	offer = {}
	home.fill()
	_ask()


func _buy() -> void:
	var back := UI.button("‹ All goods", func():
		buying = ""
		home.fill(), "Quiet")
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	add(back)
	add(UI.label("Buy %s from the planetary reserve" % buying.replace("_", " "), "Heading"))
	var g: Dictionary = home.state.stock[buying]
	pair("In storage", lots(g.have_lots) + ("" if g.days_left == null else ", enough for %s days" % UI.number(g.days_left, 1)))
	pair("Your share left", lots(_left()), "Every country may buy the same amount, once.")
	line()
	title("HOW MUCH")
	var amounts := UI.row([], 6)
	var left := _left()
	for n in [1.0, 5.0, 10.0, 25.0, 50.0, 100.0, left]:
		if n > left or (n == left and amounts.has_node("Lots_all")):
			continue
		var b := UI.button("All %s" % UI.number(n, 0 if n == roundf(n) else 1) if n == left else UI.number(n), func(): _change(func(): amount = n), "Chosen" if n == amount else "Button")
		b.name = "Lots_all" if n == left else "Lots_%d" % n
		amounts.add_child(UI.grow(b))
	add(amounts)
	title("WHO PAYS")
	var who := UI.row([], 6)
	var ways := [["companies", false, "Companies"], ["treasury", false, "Treasury"]]
	if buying in home.state.credit["for"]:
		ways.append(["treasury", true, "Public credit"])
	for way in ways:
		var b := UI.button(way[2], func(): _change(func():
			payer = way[0]
			credit = way[1]), "Chosen" if payer == way[0] and credit == way[1] else "Button")
		b.name = "Pay_" + way[2].replace(" ", "")
		who.add_child(UI.grow(b))
	add(who)
	if credit:
		note("The treasury borrows the price and pays it back from its income, with %s%% interest a day. You can still borrow %s." % [
			UI.number(home.state.credit.interest_percent_per_day, 2), UI.money(home.state.credit.left_minor)])
	line()
	if offer.is_empty():
		note("Asking for the price…")
		return
	pair("Goods, at %s a lot" % UI.money(offer.price_minor_per_lot), UI.money(offer.goods_minor))
	pair("Fee", UI.money(offer.fee_minor))
	pair("Freight", UI.money(offer.freight_minor))
	pair("Together", UI.money(offer.total_minor))
	pair("Arrives in", "%d minutes" % offer.arrives_in_minutes, "It shows at the next hourly update.")
	if not credit:
		pair("The payer has", UI.money(offer.payer_has_minor))
	var go := UI.button(("Borrow and buy for " if credit else "Buy for ") + UI.money(offer.total_minor), func():
		var bought := "%s of %s" % [lots(amount), buying.replace("_", " ")]
		if await home.act(HTTPClient.METHOD_POST, "purchases", _order().merged({"max_total_minor": offer.total_minor})):
			buying = ""
			home.app.say("You bought %s. The delivery is on its way." % bought)
			home.fill(), "Primary")
	go.name = "ConfirmBuy"
	if offer.problem != null:
		go.disabled = true
		home.footer.add_child(UI.label("✗ " + offer.problem.message, "Error", true))
	home.footer.add_child(go)
