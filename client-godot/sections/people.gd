extends "res://sections/section.gd"
## 19 Population and work, 20 Welfare

const NEEDS := {"food": "Food", "water": "Water", "shelter": "Housing", "power": "Power", "employment": "Employment", "health": "Health", "education": "Education", "environment": "Environment"}


func fill() -> void:
	if tab == "Welfare":
		_welfare()
	else:
		_jobs()


func _jobs() -> void:
	var p: Dictionary = home.state.people
	pair("People", UI.number(p.population))
	pair("Can work", UI.number(p.workforce), "Half of the people.")
	var posts := 0.0
	for j in p.jobs:
		posts += j.posts
	pair("Without work", UI.number(p.free_workers), "New buildings and projects need free workers.", UI.WARN if p.free_workers < 5000 else UI.TEXT)
	pair("Pay for one job", UI.money(p.wage_minor) + " a day")
	pair("All wages together", UI.money((posts + p.builders) * p.wage_minor) + " a day")
	if p.productivity_percent < 100:
		note("▲ People work at %s because their basic needs are not met." % share(p.productivity_percent), "Warn")
	line()
	title("WHERE PEOPLE WORK", "Jobs filled now")
	var most: float = p.jobs[0].posts if p.jobs else 1.0
	for j in p.jobs:
		_bar("Public administration" if j.type == "admin" else UI.words(j.type), j.posts, most)
	if p.builders:
		_bar("Building projects", p.builders, most)
	_bar("Upkeep of buildings", p.upkeep_workers, most)


func _bar(name: String, value: float, most: float) -> void:
	var label := UI.label(name)
	label.custom_minimum_size.x = 190
	var number := UI.label(UI.number(value), "Strong")
	number.custom_minimum_size.x = 80
	number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add(UI.row([label, Meter.new(100 * value / maxf(1, most), UI.TEAL), number]))


func _welfare() -> void:
	var d: Dictionary = home.data
	if d.welfare == null:
		note("Welfare is measured once a day. The first result comes at the end of the first full day.")
	else:
		add(UI.row([UI.grow(UI.label("Welfare yesterday", "Strong")), UI.label(share(d.welfare), "Heading")]))
		var weights: Dictionary = home.state.people.welfare_weights
		title("WHAT IT IS MADE OF", "Score, and points out of the most possible")
		for id in NEEDS:
			var value: Variant = d.needs_percent[id]
			if value == null:
				continue
			var label := UI.label(NEEDS[id])
			label.custom_minimum_size.x = 120
			var number := UI.label("%s   %s of %d" % [share(value), UI.number(value * weights[id] / 100, 1), weights[id]], "Strong")
			number.custom_minimum_size.x = 170
			number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			add(UI.row([label, Meter.new(value), number]))
		note("Food, water, housing and power show today so far. The total uses whole days.")
	line()
	title("SERVICES")
	var p: Dictionary = home.state.people
	for part in [["clinic", "Clinics care for"], ["education_center", "Schools teach"]]:
		var covered: float = p.coverage[part[0]]
		pair(part[1], "%s of %s people" % [UI.number(covered), UI.number(p.population)])
		var more := ceili((p.population - covered) / 200000.0)
		if more > 0:
			var b := UI.button("Build", func():
				home.open("build", "Catalog")
				home.section.pick(part[0]))
			b.name = "More_" + part[0]
			add(UI.row([UI.label("%d more would serve everyone. The treasury pays for them." % more, "Muted", true), b]))
	note("Clinics use medicine: 2 lots a day each. Without medicine they cannot care for anyone.")
