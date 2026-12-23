extends "res://sections/section.gd"
## 48 Economic recovery: what is wrong, emergency supplies, debt, and ways to save money


func fill() -> void:
	var s: Dictionary = home.state
	var all: Array = home.warnings().filter(func(w): return w.level != "info")
	add(UI.label("Your country is stable" if all.is_empty() else "%d problem%s to solve" % [all.size(), "" if all.size() == 1 else "s"], "Heading"))
	if all.is_empty():
		note("Nothing needs rescuing. This page helps when food, medicine or money run out.")
	for w in all:
		warning(w, w.screen_section != "recovery")
	line()
	title("EMERGENCY SUPPLIES", "From the planetary reserve")
	for r in s.reserve:
		if r.resource not in s.credit["for"]:
			continue
		var g: Dictionary = s.stock[r.resource]
		var lasts := "%s in storage" % lots(g.have_lots)
		if g.days_left != null:
			lasts += ", enough for %s days" % UI.number(g.days_left, 1)
		var b := UI.button("Buy…", func():
			var poor: bool = s.money_minor.treasury < 50 * r.all_in_minor
			home.open("economy", "Stock")
			home.section.start_buying(r.resource, "treasury", poor and s.credit.left_minor > 0))
		b.name = "Emergency_" + r.resource
		b.disabled = r.left_lots <= 0
		add(UI.row([UI.grow(UI.column([UI.label(UI.words(r.resource), "Strong"), UI.label("%s. Your share left: %s." % [lasts, lots(r.left_lots)], "Muted", true)], 0)), b]))
	line()
	title("DEBT AND CREDIT")
	pair("Public debt", UI.money(s.credit.debt_minor), "", UI.WARN if s.credit.debt_minor else UI.TEXT)
	pair("You can still borrow", UI.money(s.credit.left_minor), "Only for food, medicine and fuel. The limit follows your tax income.")
	if s.credit.debt_minor:
		pair("Interest a day", UI.money(s.credit.debt_minor * s.credit.interest_percent_per_day / 100))
	note("Debt is paid back by itself: every day a tenth of what the treasury has above three days of spending.")
	line()
	title("SAVE MONEY", "Wages paid for nothing")
	var idle: Array = s.buildings.filter(func(b): return b.running_percent < 1 and b.posts.filled > 0)
	if idle.is_empty():
		note("No building stands still while its workers are paid.")
	for b in idle:
		var stop := UI.button("Send workers home", func():
			if await home.act(HTTPClient.METHOD_PUT, "staffing/" + b.type, {"percent": 0}):
				home.app.say("Those workers can take other jobs. Click the building on the map to staff it again."))
		stop.name = "Stop_" + b.type
		add(UI.panel(UI.row([UI.grow(UI.column([UI.label(UI.words(b.type), "Strong"), UI.label("%s Wages: %s a day." % [b.limits[0].text if b.limits else "", UI.money(b.wages_minor_per_day)], "Muted", true)], 0)), stop]), "Card"))
	var tax := UI.button("Change income tax", func(): home.open("policies"))
	tax.name = "ToTax"
	add(UI.row([UI.grow(UI.label("More income for the treasury", "Muted", true)), tax]))
