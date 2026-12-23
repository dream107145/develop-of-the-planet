extends RefCounted
## 26 Supply contracts: the Contracts tab of the Trade area

const UI := preload("res://ui.gd")
const Flag := preload("res://view/flag.gd")
var trade: RefCounted  # the Trade area
var drafting := false
var partner := -1
var side := "sell"
var resource := "food"
var amount := 10.0
var price := 0.0
var days := 7
var payer := "companies"
var sure := -1  # the contract that a first click has asked to leave
var offer := {}
var _asked := 0


func _init(owner: RefCounted) -> void:
	trade = weakref(owner)


func area() -> RefCounted:
	return trade.get_ref()


func fill() -> void:
	if drafting:
		_draft()
	else:
		_list()


func _card(k: Dictionary) -> void:
	var a := area()
	var what := "%s %s of %s a day" % ["You sell" if k.selling else "You buy", a.lots(k.lots), k.resource.replace("_", " ")]
	var state := ""
	if k.active:
		state = "%d of %d deliveries made" % [k.delivered, k.days]
		if k.missed:
			state += ", %d missed" % k.missed
		state += ". Next one in %s." % a.hours(k.hours_left)
	else:
		state = "For %d days. %s" % [k.days, "Waiting for their answer, %s left." % a.hours(k.hours_left) if k.mine else "Please answer within %s." % a.hours(k.hours_left)]
	var about := "%s %s a day, at %s a lot. Deposit %s." % ["You receive" if k.selling else "You pay", UI.money(k.per_day_minor), UI.money(k.price_minor), UI.money(k.deposit_minor)]
	var buttons := UI.row([], 6)
	if not k.active and not k.mine:
		for way in ([["companies", "Accept"]] if k.selling else [["companies", "Accept, companies pay"], ["treasury", "Accept, treasury pays"]]):
			var yes := UI.button(way[1], func():
				if await a.home.act(HTTPClient.METHOD_POST, "contracts/%d/accept" % int(k.id), {"payer": way[0]}):
					a.home.app.say("The contract with %s has started. The first delivery is due in 24 hours." % k.partner.name), "Primary" if way[0] == "companies" else "Button")
			yes.name = "Accept_" + way[0]
			buttons.add_child(yes)
	var no := UI.button("Leave…" if k.active else "Withdraw" if k.mine else "Decline", func():
		if k.active and sure != int(k.id):
			sure = int(k.id)
			a.home.fill()
			return
		sure = -1
		if await a.home.act(HTTPClient.METHOD_POST, "contracts/%d/end" % int(k.id)):
			a.home.app.say("Done. The contract is over." if k.active else "Done. The offer is gone."))
	no.name = "End"
	if sure == int(k.id):
		no.text = "Leave and pay %s" % UI.money(k.leave_minor)
	buttons.add_child(no)
	var flag: Control = Flag.new(k.partner.flag, 46)
	a.add(UI.panel(UI.column([
		UI.row([flag, UI.grow(UI.column([UI.label(what, "Strong"), UI.label("With %s. %s" % [k.partner.name, state], "Muted", true)], 0)), buttons]),
		UI.label(about, "Muted", true)], 4), "Card"))


func _list() -> void:
	var a := area()
	var all: Array = a.view.contracts
	var terms: Dictionary = a.view.contract_terms
	a.note("A contract is one delivery a day at a fixed price. Both countries leave a deposit of %d%% of the total value. Whoever causes a missed delivery pays the other %d%% of its value from it. %d misses end the contract." % [
		terms.deposit_percent, terms.deposit_percent, terms.misses])
	for part in [["OFFERS TO YOU", all.filter(func(k): return not k.active and not k.mine)], ["RUNNING CONTRACTS", all.filter(func(k): return k.active)], ["YOUR OFFERS", all.filter(func(k): return not k.active and k.mine)]]:
		if part[1]:
			a.title(part[0])
			for k in part[1]:
				_card(k)
	if all.is_empty():
		a.note("You have no contracts yet.", "")
	var go := UI.button("Offer a contract", func():
		drafting = true
		partner = -1
		_suggest()
		a.home.fill(), "Primary")
	go.name = "NewContract"
	if a.home.state.stage < terms.stage:
		go.disabled = true
		a.home.footer.add_child(UI.label("✗ Contracts need civilization stage %d." % terms.stage, "Error", true))
	a.home.footer.add_child(go)


func _suggest() -> void:
	var g: Dictionary = area().data(resource)
	price = roundf((g.last_minor if g.last_minor != null else g.reference_minor) / 100)


func _change(change: Callable) -> void:
	change.call()
	offer = {}
	area().home.fill()
	ask()


func _body() -> Dictionary:
	return {"partner_slot": partner, "side": side, "resource": resource, "lots": amount, "price_minor": int(price * 100), "days": days, "payer": payer}


func ask() -> void:
	if not drafting or partner < 0:
		return
	_asked += 1
	var mine := _asked
	var a := area()
	var reply: Dictionary = await a.home.app.api.post("countries/%s/contracts/preview" % a.home.country.id, _body())
	if mine != _asked or not a.home.is_inside_tree() or a.home.section != a or not drafting:
		return
	if reply.ok:
		offer = reply.data
		a.home.fill()
	else:
		a.home.app.say(reply.message)


func _draft() -> void:
	var a := area()
	var back := UI.button("‹ All contracts", func():
		drafting = false
		a.home.fill(), "Quiet")
	back.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	a.add(back)
	a.add(UI.label("Offer a contract", "Heading"))
	var left := UI.column([UI.label("WITH WHOM", "Section")], 6)
	var right := UI.column([], 9)
	left.custom_minimum_size.x = 380
	a.add(UI.row([UI.grow(left), UI.grow(right)], 24))
	var ready: Array = a.view.countries.filter(func(c): return c.can_sign)
	ready.sort_custom(func(x, y): return x.hubs < y.hubs)
	if ready.is_empty():
		left.add_child(UI.label("No other country has reached civilization stage %d yet." % a.view.contract_terms.stage, "Muted", true))
	for c in ready:
		var kept: String = "No contracts so far" if c.reliability_percent == null else "Kept %d%% of deliveries" % c.reliability_percent
		var b := UI.button("%s\n%s. Transport %s a lot." % [c.name, kept, UI.money(c.hubs * a.view.freight_minor_per_hub)], func(): _change(func(): partner = int(c.slot)), "Chosen" if partner == int(c.slot) else "Button")
		b.name = "With_%d" % c.slot
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		left.add_child(b)
	if a.view.countries.any(func(c): return c.computer):
		left.add_child(UI.label("Computer-run countries do not sign contracts. They trade on the market.", "Muted", true))
	var sides := UI.row([], 6)
	for s in [["sell", "You sell"], ["buy", "You buy"]]:
		var b := UI.button(s[1], func(): _change(func(): side = s[0]), "Chosen" if side == s[0] else "Button")
		b.name = "Contract_" + s[0]
		sides.add_child(UI.grow(b))
	right.add_child(sides)
	var which := OptionButton.new()
	which.name = "Good"
	for g in a.view.goods:
		which.add_item(UI.words(g.resource))
		if g.resource == resource:
			which.select(which.item_count - 1)
	which.item_selected.connect(func(n): _change(func():
		resource = a.view.goods[n].resource
		_suggest()))
	var g: Dictionary = a.data(resource)
	right.add_child(UI.row([UI.grow(UI.label("Good", "Muted")), which]))
	var flow: Dictionary = a.home.state.stock.get(resource, {})
	right.add_child(UI.pair("In storage", a.lots(g.have_lots)))
	if flow:
		right.add_child(UI.pair("You make and use a day", "%s and %s" % [UI.number(flow.made_lots, 1), a.lots(flow.used_lots)]))
	right.add_child(UI.label("LOTS A DAY", "Section"))
	right.add_child(a.number_row("DayAmount", amount, 0.001, 1000, [1, 5, 10, 50, 100], func(v): _change(func(): amount = v)))
	right.add_child(UI.label("PRICE FOR A LOT", "Section"))
	right.add_child(a.number_row("DayPrice", price, ceilf(g.lowest_minor / 100), floorf(g.highest_minor / 100), [], func(v): _change(func(): price = v)))
	right.add_child(UI.label("HOW MANY DAYS", "Section"))
	right.add_child(a.number_row("Days", days, 2, a.view.contract_terms.most_days, [3, 7, 14, 30], func(v): _change(func(): days = int(v))))
	if side == "buy":
		var who := UI.row([UI.grow(UI.label("Who pays", "Muted"))], 6)
		for way in [["companies", "Companies"], ["treasury", "Treasury"]]:
			who.add_child(UI.button(way[1], func(): _change(func(): payer = way[0]), "Chosen" if payer == way[0] else "Button"))
		right.add_child(who)
	right.add_child(HSeparator.new())
	if partner < 0:
		right.add_child(UI.label("Choose a country to see the result.", "Muted", true))
		return
	if offer.is_empty():
		right.add_child(UI.label("Asking for the result…", "Muted"))
		return
	var stop: bool = offer.problem != null
	if stop:
		a.home.footer.add_child(UI.label("✗ " + offer.problem.message, "Error", true))
	else:
		right.add_child(UI.pair("You receive a day" if side == "sell" else "You pay a day, with fee and transport", UI.money(offer.per_day_minor)))
		right.add_child(UI.pair("Your deposit", UI.money(offer.deposit_minor), "Taken when they accept. What is left comes back at the end."))
		right.add_child(UI.pair("A missed delivery costs", UI.money(offer.miss_minor), "Paid by the side that caused it."))
	var go := UI.button("Send the offer", func():
		if await a.home.act(HTTPClient.METHOD_POST, "contracts", _body()):
			drafting = false
			a.home.app.say("Your offer is sent. %s has %d days to answer." % [offer.partner.name, a.view.contract_terms.offer_days])
			a.home.fill(), "Primary")
	go.name = "SendOffer"
	go.disabled = stop
	a.home.footer.add_child(go)
