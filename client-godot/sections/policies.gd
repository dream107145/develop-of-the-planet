extends "res://sections/section.gd"
## 22 Policies: income tax, with what it would move at today's pay

var wanted := -1.0  # percent the player is looking at
var effect := {}
var _asked := 0


func enter() -> void:
	var tax: Dictionary = home.state.policies.income_tax
	wanted = tax.percent if tax.next_percent == null else tax.next_percent
	_ask()


func renew() -> void:
	_ask()


func leave() -> void:
	effect = {}


func _ask() -> void:
	_asked += 1
	var mine := _asked
	var reply: Dictionary = await home.app.api.post("countries/%s/policies/income_tax/preview" % home.country.id, {"percent": wanted})
	if mine == _asked and home.is_inside_tree() and home.section == self and reply.ok:
		effect = reply.data
		home.fill()


func choose(percent: float) -> void:
	wanted = clampf(percent, 0, home.state.policies.income_tax.max_percent)
	home.fill()
	_ask()


func fill() -> void:
	var tax: Dictionary = home.state.policies.income_tax
	add(UI.label("Income tax", "Heading"))
	note("Taken from wages and other pay. It fills the treasury, and leaves people less to spend.")
	pair("Today", share(tax.percent))
	pair("From tomorrow", share(tax.percent if tax.next_percent == null else tax.next_percent), "A change starts at midnight, planet time.", UI.TEXT if tax.next_percent == null else UI.GOLD)
	line()
	title("NEW RATE", "0% to " + share(tax.max_percent))
	var choice := UI.row([], 6)
	for step in [-5, -1, 0, 1, 5]:
		if step == 0:
			var now := UI.label(share(wanted), "Heading")
			now.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			choice.add_child(UI.grow(now))
			continue
		var b := UI.button(("+%d" if step > 0 else "%d") % step, func(): choose(wanted + step))
		b.name = "Tax%s%d" % ["Up" if step > 0 else "Down", absi(step)]
		b.custom_minimum_size.x = 62
		b.disabled = wanted >= tax.max_percent if step > 0 else wanted <= 0
		choice.add_child(b)
	add(choice)
	if not effect.is_empty() and effect.percent == wanted:
		title("WHAT IT DOES", "At today's pay")
		pair("All pay in a day", UI.money(effect.pay_per_day_minor))
		pair("Tax now", UI.money(effect.tax_now_minor) + " a day")
		pair("Tax with %s" % share(wanted), UI.money(effect.tax_then_minor) + " a day")
		var change: float = effect.tax_then_minor - effect.tax_now_minor
		pair("Treasury", ("+" if change > 0 else "") + UI.money(change) + " a day", "", UI.GOOD if change > 0 else UI.TEXT)
		pair("Households", ("+" if change < 0 else "") + UI.money(-change) + " a day", "", UI.GOOD if change < 0 else UI.TEXT)
	var set_already: float = tax.percent if tax.next_percent == null else tax.next_percent
	var go := UI.button("Set income tax to %s from tomorrow" % share(wanted), func():
		if await home.act(HTTPClient.METHOD_PUT, "policies/income_tax", {"percent": wanted}):
			home.app.say("From tomorrow, income tax is %s." % share(wanted)), "Primary")
	go.name = "ConfirmTax"
	go.disabled = wanted == set_already
	home.footer.add_child(go)
	line()
	title("STAFFING")
	note("How many people work in each kind of building is also yours to decide. Click a building on the map.")
	for b in home.state.buildings:
		if b.target_percent < 100:
			pair(UI.words(b.type), "Staffing " + share(b.target_percent), "", UI.WARN)
