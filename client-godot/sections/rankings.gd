extends "res://sections/section.gd"
## 28 Rankings: countries of the same age, one score with its parts, and special rankings

const Flag := preload("res://view/flag.gd")
const Profile := preload("res://view/profile.gd")
const BOARDS := {  # name, unit, what it measures
	"overall": ["Overall", "points", "The National Development Index, from 0 to 100."],
	"economy": ["Economy", "C a day", "What the country produces, at the same fixed prices for everyone."],
	"trade": ["Trade", "lots a day", "Goods that arrived from or went to other countries."],
	"technology": ["Technology", "kinds", "Different kinds of upgraded buildings."],
	"welfare": ["Welfare", "%", "How well people live."],
	"environment": ["Environment", "%", "How clean the country is."],
}
const PARTS := {
	"economy": "Economy", "welfare": "Welfare", "technology": "Technology", "infrastructure": "Housing, networks and deliveries", "finance": "Sound finances",
	"diplomacy": "Contracts and partners", "environment": "Environment"}
const FIRST := 10
var view := {}
var board := "overall"
var _fresh := true
var _all := false  # show every country instead of the first ten and the player's own


func enter() -> void:
	_fresh = true
	_load()


func renew() -> void:
	_load()


func _load() -> void:
	var reply: Dictionary = await home.app.api.fetch("planets/%s/rankings" % home.country.planet_id)
	if not reply.ok or not home.is_inside_tree() or home.section != self:
		return
	view = reply.data
	if _fresh:  # start with the player's own age group
		_fresh = false
		for d in view.divisions:
			if _mine(d):
				tab = d.name
	home.fill()


func _mine(group: Dictionary) -> Dictionary:
	for c in group.countries:
		if int(c.slot) == int(home.country.slot):
			return c
	return {}


static func value(name: String, number: Variant) -> String:
	if number == null:
		return "No score yet"
	return UI.number(number, 2 if name == "overall" else 0 if name in ["economy", "technology"] and number == roundf(number) else 1) + ("%" if BOARDS[name][1] == "%" else "")


func fill() -> void:
	if view.is_empty():
		note("Loading the rankings…")
		return
	var group: Dictionary = view.divisions.filter(func(d): return d.name == tab)[0]
	var until := "to day %d" % (group.to_day + 1) if group.to_day != null else "onward"
	title("SEASON %d" % view.season.number, "%d day%s left" % [view.season.days_left, "" if view.season.days_left == 1 else "s"])
	note("Countries in their day %d %s. Countries of other ages are ranked separately." % [group.from_day + 1, until])
	var choice := UI.row([], 6)
	for id in BOARDS:
		var b := UI.grow(UI.button(BOARDS[id][0], func():
			board = id
			home.fill(), "TabOn" if id == board else "Tab"))
		b.name = "Board_" + id
		b.alignment = HORIZONTAL_ALIGNMENT_CENTER
		choice.add_child(b)
	add(choice)
	note(BOARDS[board][2] + " Mean of the last %d days." % view.score_days)
	_table(group)
	if group.players < view.award_players:
		note("Medals are given at the end of a season if at least %d players take part in an age group. Now: %d. The ranking works without them." % [view.award_players, group.players])
	else:
		note("The first three on each list get a medal at the end of the season. Medals are an honor only: no money, no advantage.")
	for d in view.divisions:
		var me := _mine(d)
		if me:
			_score(me)


func _table(group: Dictionary) -> void:
	var list: Array = group.countries.duplicate()
	list.sort_custom(func(a, b):
		var x: Array = [a.places.get(board, 999), -(a.values[board] if a.values[board] != null else -1.0), a.slot]
		var y: Array = [b.places.get(board, 999), -(b.values[board] if b.values[board] != null else -1.0), b.slot]
		return x < y)
	var head := UI.row([], 12)
	for h in [["Rank", 46], ["Country", 0], ["President", 130], ["Trend" if board == "overall" else "", 130], [BOARDS[board][0] + (" score" if board == "overall" else ", " + BOARDS[board][1]), 150]]:
		var l := UI.label(h[0], "Small")
		l.uppercase = true
		l.custom_minimum_size.x = h[1]
		if h[1] == 150:
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		head.add_child(l if h[1] else UI.grow(l))
	add(UI.panel(head, "Card"))
	if list.is_empty():
		note("No country has this age now.")
	for n in list.size():
		var c: Dictionary = list[n]
		var mine := int(c.slot) == int(home.country.slot)
		if n >= FIRST and not _all and not mine:
			continue
		var place := UI.label(str(int(c.places[board])) if c.places.has(board) else "–", "Strong")
		place.custom_minimum_size.x = 34
		if c.places.get(board, 9) <= 3:
			place.add_theme_color_override("font_color", Profile.COLORS[int(c.places[board])])
		var name := UI.button(c.name, home.show_profile.bind(int(c.slot)), "Quiet")
		name.name = "Profile_%d" % c.slot
		name.alignment = HORIZONTAL_ALIGNMENT_LEFT
		var about := UI.label("Computer" if c.computer else "You" if mine else c.player, "Muted")
		about.custom_minimum_size.x = 130
		var why := ""
		if not c.computer and not c.places.has(board):
			why = "after %d whole days" % view.score_days if c.scored_days < view.score_days else "being checked"
		var change := UI.label(why if why else _change(c) if board == "overall" else "", "Muted")
		change.custom_minimum_size.x = 130
		var number := UI.label(value(board, c.values[board]), "Strong")
		number.custom_minimum_size.x = 150
		number.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		var row := UI.row([place, Flag.new(c.flag, 34), UI.grow(name), about, change, number], 12)
		var card := UI.panel(row, "CardOn" if mine else "Card")
		var look: StyleBox = home.get_theme_stylebox("panel", "CardOn" if mine else "Card").duplicate()
		look.content_margin_top = 2
		look.content_margin_bottom = 2
		card.add_theme_stylebox_override("panel", look)
		add(card)
	if list.size() > FIRST:
		var more := UI.button("Show the first %d" % FIRST if _all else "Show all %d countries" % list.size(), func():
			_all = not _all
			home.fill(), "Quiet")
		more.name = "ShowAll"
		add(more)


static func _change(c: Dictionary) -> String:
	if c.week_change == null or c.week_change == 0:
		return ""
	return "%s %s in a week" % ["▲" if c.week_change > 0 else "▼", UI.number(absf(c.week_change), 1)]


## The player's own score, part by part, with the points still open in each.
func _score(me: Dictionary) -> void:
	line()
	title("YOUR SCORE", value("overall", me.values.overall))
	if me.parts == null:
		note("Your first score appears after the first whole day.")
		return
	for id in PARTS:
		var weight: float = view.weights[id]
		var label := UI.label(PARTS[id])
		label.custom_minimum_size.x = 270
		var points := UI.label("%s of %d points" % [UI.number(me.parts[id] * weight / 100, 1), weight], "Strong")
		points.custom_minimum_size.x = 150
		points.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		add(UI.row([label, Meter.new(me.parts[id]), points], 12))
	note("Money, population and time played earn no points by themselves. Goods given away or traded in circles between friends do not count either, once the operator has marked them as unfair.")
