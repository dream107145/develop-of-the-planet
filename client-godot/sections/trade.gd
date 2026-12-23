extends "res://sections/section.gd"
## 23 Marketplace, 24 Trade order, 25 Transportation

const Bars := preload("res://view/bars.gd")
const Flag := preload("res://view/flag.gd")
const Balance := preload("res://view/balance.gd")
const Contracts := preload("res://sections/contracts.gd")
const LASTING := {24: "1 day", 72: "3 days", 168: "7 days"}
var view := {}  # the last answer about the market
var good := ""
var side := "buy"
var amount := 10.0
var price := 0.0  # C per lot
var payer := "companies"
var hours_open := 24
var offer := {}
var _asked := 0
var contracts := Contracts.new(self)


func width() -> int:
	return 520 if tab == "Shipments" else wide


func enter() -> void:
	_load()


func renew() -> void:
	_load()


func leave() -> void:
	good = ""
	offer = {}
	home.show_routes([])


func _load() -> void:
	var reply: Dictionary = await home.app.api.fetch("countries/%s/trade" % home.country.id)
	if reply.ok and home.is_inside_tree() and home.section == self:
		view = reply.data
		home.fill()
		if good:
			_ask()
		contracts.ask()


func fill() -> void:
	home.show_routes(view.get("shipments", []) if tab == "Shipments" else [])
	if view.is_empty():
		note("Asking for the latest prices…")
		return
	match tab:
		"Market":
			_trade() if good else _market()
		"Orders":
			_orders()
		"Contracts":
			contracts.fill()
		"Shipments":
			_shipments()


static func per_lot(minor: Variant) -> String:
	return "–" if minor == null else UI.money(minor)


## The best offer of another country, or null.
static func best(book: Array) -> Variant:
	for level in book:
		if not level.mine:
			return level
	return null


const COLUMNS := [["Commodity", 176, ""], ["Last price", 104, "For one lot"], ["24h change", 90, "How the price has changed"], ["Supply vs demand", 150, "Lots offered (blue) and lots wanted (red) now"],
	["Best offer", 108, "Delivered to you, with fee and transport"], ["Your stock", 84, "Lots of your companies"], ["Market status", 120, ""]]


func _market() -> void:
	note("Countries buy from and sell to each other here. Prices are for one lot. Click a good to trade it.")
	var head := UI.row([], 10)
	for c in COLUMNS:
		var h := UI.label(c[0], "Small")
		h.uppercase = true
		h.tooltip_text = c[2]
		h.mouse_filter = Control.MOUSE_FILTER_PASS
		head.add_child(_cell(h, c[1], c != COLUMNS[0]))
	add(UI.panel(head, "Card"))
	for g in view.goods:
		var sell: Variant = best(g.sell)
		var change := UI.label("–" if g.change_percent == null else "%s%s%%" % ["+" if g.change_percent > 0 else "", UI.number(g.change_percent, 1)])
		if g.change_percent:
			change.add_theme_color_override("font_color", UI.GOOD if g.change_percent > 0 else UI.BAD)
		var offered := 0.0
		var wanted := 0.0
		for l in g.sell:
			offered += l.lots
		for l in g.buy:
			wanted += l.lots
		var state := ["No offers", UI.MUTED]
		if wanted > offered:
			state = ["High demand", UI.AMBER]
		elif offered > 0 and wanted > 0:
			state = ["Active", UI.GOOD]
		elif offered > 0:
			state = ["For sale", UI.BLUE]
		var cells := [good_name(g.resource), UI.label(per_lot(g.last_minor), "Strong"), change, Balance.new(offered, wanted), UI.label(per_lot(sell.all_in_minor if sell else null)),
			UI.label(UI.number(g.have_lots, 0 if g.have_lots >= 100 else 1), "Strong"), UI.chip(state[0], state[1])]
		var row := UI.row([], 10)
		for n in cells.size():
			row.add_child(_cell(cells[n], COLUMNS[n][1], n > 0))
		add(UI.tile(row, choose.bind(g.resource), "Trade_" + g.resource, false, 50))
	note("“–” means that nobody offers or has traded this good lately. The planetary reserve also sells every country a small share: see Economy, Stock.")


## One cell of the table, as wide as its column.
static func _cell(c: Control, wide: float, middle: bool) -> Control:
	if not middle:
		c.custom_minimum_size.x = wide
		return UI.grow(c)
	var box := CenterContainer.new()
	box.custom_minimum_size.x = wide
	box.add_child(c)
	return box


func data(id: String) -> Dictionary:
	for g in view.goods:
		if g.resource == id:
			return g
	return {}


## Open one good. The first suggestion is a price at which the trade happens at once, if there is one.
func choose(id: String, to := "") -> void:
	good = id
	tab = "Market"
	var g := data(id)
	side = to if to else "sell" if best(g.sell) == null and best(g.buy) != null else "buy"
	payer = "companies"
	amount = 10.0
	_suggest()
	home.fill()
	_ask()


func _suggest() -> void:
	var g := data(good)
	var other: Variant = best(g.sell if side == "buy" else g.buy)
	price = roundf((other.price_minor if other else g.last_minor if g.last_minor != null else g.reference_minor) / 100)


func _change(change: Callable) -> void:
	change.call()
	offer = {}
	home.fill()
	_ask()


func _order() -> Dictionary:
	return {"resource": good, "side": side, "lots": amount, "price_minor": int(price * 100), "payer": payer, "hours": hours_open}


func _ask() -> void:
	_asked += 1
	var mine := _asked
	var reply: Dictionary = await home.app.api.post("countries/%s/orders/preview" % home.country.id, _order())
	if mine != _asked or not home.is_inside_tree() or home.section != self or not good:
		return
	if reply.ok:
		offer = reply.data
		home.fill()
	else:
		home.app.say(reply.message)


func _trade() -> void:
	var g := data(good)
	var back := UI.button("‹ All goods", func():
		good = ""
		home.fill(), "Quiet")
	back.name = "AllGoods"
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	add(back)
	var left := UI.column([UI.row([Icons.icon(good, UI.AMBER, 34), UI.column([UI.label("Commodity", "Kicker"), UI.label(UI.words(good), "Heading")], -2)], 12)], 9)
	var right := UI.column([], 9)
	left.custom_minimum_size.x = 440
	var both := UI.row([UI.grow(left), UI.grow(right)], 24)
	add(both)
	left.add_child(UI.label("PRICE BY DAY", "Section"))
	if g.days.is_empty():
		left.add_child(UI.label("Nobody has traded this in the last 30 days. The normal price is %s." % UI.money(g.reference_minor), "Muted", true))
	else:
		left.add_child(Bars.new(g.days, g.reference_minor))
		left.add_child(UI.label("Dashed: the normal price, %s. Bars: lots traded." % UI.money(g.reference_minor), "Muted", true))
	left.add_child(_book("FOR SALE", g.sell, "Nobody sells this now."))
	left.add_child(_book("WANTED", g.buy, "Nobody wants to buy this now."))
	_form(right, g)


func _book(name: String, levels: Array, none: String) -> Control:
	if levels.is_empty():
		return UI.panel(UI.column([UI.label(name, "Section"), UI.label(none, "Muted")], 4), "Card")
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 14)
	for head in [name, "Lots", "Delivered to you" if name == "FOR SALE" else ""]:
		grid.add_child(UI.grow(UI.label(head, "Section")))
	for l in levels.slice(0, 5):
		grid.add_child(UI.label(UI.money(l.price_minor), "Strong"))
		grid.add_child(UI.label(UI.number(l.lots, 0 if l.lots == roundf(l.lots) else 1)))
		grid.add_child(UI.label("Yours" if l.mine else UI.money(l.all_in_minor) if l.all_in_minor != null else "", "Muted"))
	return UI.panel(UI.column([grid], 4), "Card")


func _form(to: Control, g: Dictionary) -> void:
	var sides := UI.row([], 6)
	for s in [["buy", "Buy"], ["sell", "Sell"]]:
		var b := UI.button(s[1], func(): _change(func():
			side = s[0]
			_suggest()), "Chosen" if side == s[0] else "Button")
		b.name = "Side_" + s[0]
		sides.add_child(UI.grow(b))
	to.add_child(sides)
	to.add_child(UI.pair("Your companies have", lots(g.have_lots)))
	to.add_child(UI.label("HOW MANY LOTS", "Section"))
	var most: float = g.have_lots if side == "sell" else view.storage_free_lots
	to.add_child(number_row("Amount", amount, 0.001, maxf(0.001, most), [1, 5, 10, 50, 100].filter(func(n): return n <= most), func(v): _change(func(): amount = v)))
	to.add_child(UI.label("HIGHEST PRICE FOR A LOT" if side == "buy" else "LOWEST PRICE FOR A LOT", "Section"))
	var row := number_row("Price", price, ceilf(g.lowest_minor / 100), floorf(g.highest_minor / 100), [], func(v): _change(func(): price = v))
	for way in [["−1%", 0.99], ["+1%", 1.01]]:
		row.add_child(UI.button(way[0], func(): _change(func(): price = clampf(roundf(price * way[1]), ceilf(g.lowest_minor / 100), floorf(g.highest_minor / 100)))))
	var now := UI.button("Best now", func(): _change(_suggest))
	now.name = "BestPrice"
	now.tooltip_text = "The price of the best offer at the moment"
	row.add_child(now)
	to.add_child(row)
	if side == "buy":
		var who := UI.row([UI.grow(UI.label("Who pays", "Muted"))], 6)
		for way in [["companies", "Companies"], ["treasury", "Treasury"]]:
			var b := UI.button(way[1], func(): _change(func(): payer = way[0]), "Chosen" if payer == way[0] else "Button")
			b.name = "Payer_" + way[0]
			who.add_child(b)
		to.add_child(who)
	var time := UI.row([UI.grow(UI.label("Wait for a partner", "Muted"))], 6)
	for n in LASTING:
		time.add_child(UI.button(LASTING[n], func(): _change(func(): hours_open = n), "Chosen" if hours_open == n else "Button"))
	to.add_child(time)
	to.add_child(HSeparator.new())
	_result(to)


## A number to type, with buttons for common values.
func number_row(name: String, value: float, least: float, most: float, quick: Array, set_to: Callable) -> HBoxContainer:
	var box := SpinBox.new()
	box.name = name
	box.min_value = least
	box.max_value = most
	box.step = 0.001 if least < 1 else 1.0
	box.custom_arrow_step = 1
	box.value = value
	box.custom_minimum_size.x = 130
	box.value_changed.connect(func(v): set_to.call_deferred(v))
	var row := UI.row([box], 6)
	for n in quick:
		var b := UI.button(str(n), func(): set_to.call(float(n)), "Chosen" if value == n else "Button")
		b.name = "%s_%d" % [name, n]
		row.add_child(b)
	return row


func _result(to: Control) -> void:
	if offer.is_empty():
		to.add_child(UI.label("Asking for the result…", "Muted"))
		return
	var stop: bool = offer.problem != null
	if not stop:
		if offer.at_once_lots:
			to.add_child(UI.pair("Traded at once", lots(offer.at_once_lots)))
			to.add_child(UI.pair("Goods, at %s a lot" % UI.money(offer.average_price_minor), UI.money(offer.goods_minor)))
			if side == "buy":
				to.add_child(UI.pair("Fee", UI.money(offer.fee_minor)))
				to.add_child(UI.pair("Transport", UI.money(offer.freight_minor), "Half of it goes to the transport terminal of your own companies."))
				to.add_child(UI.pair("Together", UI.money(offer.total_minor)))
			else:
				to.add_child(UI.pair("Your companies receive", UI.money(offer.goods_minor + floorf(offer.freight_minor / 2)), "The price and half of the transport costs, paid when the goods arrive."))
			to.add_child(UI.label("Arrives with the next hourly update.", "Muted", true))
		if offer.waits_lots:
			to.add_child(UI.pair("Waits for a partner", lots(offer.waits_lots)))
			if side == "buy":
				to.add_child(UI.pair("Money set aside for it", UI.money(offer.reserved_minor), "Enough for the longest route. What is not needed comes back."))
			else:
				to.add_child(UI.label("These goods are set aside until then. You can cancel at any time.", "Muted", true))
	var act: String = "Buy" if side == "buy" else "Sell"
	var go := UI.button("%s %s at %s or %s" % [act, lots(amount), UI.money(price * 100), "less" if side == "buy" else "more"], func():
		var done: float = offer.at_once_lots
		var what := good.replace("_", " ")
		var body := _order()
		if side == "buy":
			body.max_total_minor = offer.most_minor
		if await home.act(HTTPClient.METHOD_POST, "orders", body):
			var sent := "%s of %s will arrive with the next update." % [lots(done), what] if done else ""
			home.app.say(sent if done == body.lots else sent + " The rest of your order waits for a partner." if done else "Your order waits for a partner.")
			good = ""
			tab = "Shipments" if done else "Orders"
			home.fill(), "Primary")
	go.name = "ConfirmOrder"
	go.disabled = stop
	if stop:
		home.footer.add_child(UI.label("✗ " + offer.problem.message, "Error", true))
	home.footer.add_child(go)


func _orders() -> void:
	title("WAITING FOR A PARTNER", "%d of %d" % [view.orders.size(), view.orders_limit])
	if view.orders.is_empty():
		note("You have no open orders. An order waits here when nobody offers your price yet.")
	for o in view.orders:
		var stop := UI.button("Cancel", func():
			if await home.act(HTTPClient.METHOD_POST, "orders/%d/cancel" % int(o.id)):
				home.app.say("The order is cancelled. What was set aside is yours again."))
		stop.name = "CancelOrder"
		var what := "%s %s of %s at %s" % ["Buy" if o.side == "buy" else "Sell", lots(o.left_lots), o.resource.replace("_", " "), UI.money(o.price_minor)]
		var more := "%s left." % hours(o.hours_left)
		if o.left_lots < o.lots:
			more = "%s of %s already traded. " % [lots(o.lots - o.left_lots), lots(o.lots)] + more
		if o.reserved_minor:
			more += " The %s set aside %s." % ["treasury has" if o.payer == "treasury" else "companies have", UI.money(o.reserved_minor)]
		add(UI.panel(UI.row([UI.grow(UI.column([UI.label(what, "Strong"), UI.label(more, "Muted", true)], 0)), stop]), "Card"))


func _shipments() -> void:
	title("TRANSPORT TERMINAL")
	var t: Dictionary = view.terminal_lots
	add(UI.row([Meter.new(100 * t.used_today / maxf(1, t.per_day), UI.TEAL), UI.label("%s of %s lots today" % [UI.number(t.used_today), UI.number(t.per_day)], "Strong")]))
	note("Everything you buy or sell passes through it. If it is full, orders wait until midnight.")
	line()
	title("ON THE WAY")
	if view.shipments.is_empty():
		note("Nothing is on the way. Goods travel less than an hour and arrive with the next update.")
	for s in view.shipments:
		var way := UI.label("▼ In" if s.incoming else "▲ Out", "Strong")
		way.add_theme_color_override("font_color", UI.TEAL if s.incoming else UI.GOLD)
		way.custom_minimum_size.x = 56
		var text := "%s of %s" % [lots(s.lots), s.resource.replace("_", " ")]
		var about := "%s %s, %d minutes, worth %s" % ["From" if s.incoming else "To", s.partner.name, s.minutes, UI.money(s.value_minor)]
		var flag: Control = Flag.new(s.partner.flag, 40) if s.partner.flag else Control.new()
		add(UI.panel(UI.row([way, flag, UI.grow(UI.column([UI.label(text, "Strong"), UI.label(about, "Muted", true)], 0))]), "Card"))
