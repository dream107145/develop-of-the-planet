extends RefCounted
## What everyone may know about a country: flag, records, story and medals. Used by two screens.

const UI := preload("res://ui.gd")
const Flag := preload("res://view/flag.gd")
const PLACES := {1: "Gold", 2: "Silver", 3: "Bronze"}
const COLORS := {1: Color("ffd25e"), 2: Color("d5dde4"), 3: Color("e0965a")}
const RECORDS := {"score": "Best daily score", "gdp": "Most produced in a day", "welfare": "Best welfare"}
const STORY := {"founded": "Founded", "built": "First new building", "upgraded": "First upgraded building", "traded": "First trade", "contract": "First kept contract with a player"}


static func parts(p: Dictionary) -> Array:
	var out := []
	var who := UI.column([UI.label(p.name, "Heading"), UI.label("Capital: " + p.capital, "Muted"), UI.label("Led by a computer" if p.computer else "President: " + p.player, "Muted")], 0)
	out.append(UI.row([Flag.new(p.flag, 110), who], 18))
	out.append(UI.pair("Civilization", "Stage %d" % p.stage))
	out.append(UI.pair("Founded", "Day %d" % p.founded_day))
	var place: Variant = p.standing.places.get("overall")
	out.append(UI.pair("Age group", p.division + ("" if place == null else ", place %d" % place)))
	out.append(UI.pair("Score now", "None yet" if p.standing.values.overall == null else UI.number(p.standing.values.overall, 2)))
	if p.contracts.due:
		out.append(UI.pair("Contract deliveries made", "%d of %d" % [p.contracts.met, p.contracts.due]))
	out.append(HSeparator.new())
	out.append(UI.label("MEDALS", "Section"))
	if p.medals.is_empty():
		out.append(UI.label("None yet. Seasons last 60 days, and the best three of a large enough age group get one.", "Muted", true))
	for m in p.medals:
		var disc := UI.label("●", "Big")
		disc.add_theme_color_override("font_color", COLORS[int(m.place)])
		out.append(UI.row([disc, UI.label("%s for %s, %s group, season %d. %d countries took part." % [PLACES[int(m.place)], m.board, m.division, m.season, m.of], "", true)]))
	out.append(HSeparator.new())
	out.append(UI.label("RECORDS", "Section"))
	if p.records.is_empty():
		out.append(UI.label("The first records appear after one whole day.", "Muted", true))
	for id in RECORDS:
		if p.records.has(id):
			var r: Dictionary = p.records[id]
			var number := UI.number(r.value, 1) if id == "score" else UI.number(r.value, 1) + "%" if id == "welfare" else UI.number(r.value) + " C"
			out.append(UI.pair("%s (day %d)" % [RECORDS[id], r.day], number))
	out.append(HSeparator.new())
	out.append(UI.label("STORY", "Section"))
	for e in p.story:
		out.append(UI.pair("Reached civilization stage %d" % e.stage if e.kind == "stage" else STORY[e.kind], "Day %d" % e.day))
	if p.story.is_empty():
		out.append(UI.label("The story begins after the first day.", "Muted", true))
	return out
