extends "res://screens/screen.gd"
## 06 Country creation: names, flag, capital and focus, then one confirmation

const COLORS := ["#14294b", "#2c5f9e", "#3f9fb5", "#1f6b45", "#7fa650", "#ecd09a", "#d9822b", "#b3372f", "#6d3f7d", "#1c1f24", "#ffffff"]
const FOCUSES := {"food": ["Food and welfare", "Goals about farming, health and schools"], "industry": ["Industry", "Goals about mines, factories and building"], "trade": ["Trade", "Goals about selling and buying abroad"]}
var charter: Dictionary
var flag := {"pattern": "bands", "colors": ["#14294b", "#ecd09a", "#ffffff"], "emblem": "compass"}
var focus := "food"
# One key for this whole screen: however often it is sent, the server claims and pays only once.
var _key := Crypto.new().generate_random_bytes(16).hex_encode()
var _name := LineEdit.new()
var _capital := LineEdit.new()
var _picture: Control
var _options := UI.column([], 8)
var _error := UI.label("", "Error", true)
var _go: Button
var _back: Button
var _asked := false
var _color_role := 0


func _ready() -> void:
	charter = args.charter
	var map := MapView.new(app.maps[args.planet.id])
	map.still = true
	map.mouse_filter = MOUSE_FILTER_IGNORE
	map.focus_mode = FOCUS_NONE
	map.inset = Vector4(0, 54, 610, 130)
	map.show_countries([charter])
	map.select(int(charter.slot))
	put(map, PRESET_FULL_RECT)
	map.focus_on(int(charter.slot), 0.86)
	_back = UI.button("Back to the map", app.go.bind("map", {"planet": args.planet, "slot": int(charter.slot)}))
	var head := UI.label("Found your nation — " + args.planet.name, "Title")
	head.add_theme_font_size_override("font_size", 27)
	with_icon(_back, "back", 14)
	top_strip([_back, UI.grow(Control.new()), head, UI.grow(Control.new())])
	app.place(args.planet.name)
	var facts := HFlowContainer.new()
	facts.add_theme_constant_override("h_separation", 26)
	for fact in [["Land", PROFILES[charter.profile]], ["Sea access", "Yes" if charter.coastal else "No"], ["People", UI.number(args.package.population)], ["Treasury", UI.short_money(args.package.money_minor.gov)]]:
		facts.add_child(UI.row([UI.label(fact[0], "Muted"), UI.label(fact[1], "Strong")], 6))
	for kind in charter.deposits:
		facts.add_child(UI.row([Deposit.new(kind), UI.label(UI.words(kind))], 5))
	put(UI.panel(facts), PRESET_BOTTOM_WIDE, 20, -20, -620, -20).grow_vertical = GROW_DIRECTION_BEGIN
	for field in [_name, _capital]:
		field.max_length = 24
		field.text_changed.connect(func(_t): _changed())
	_name.text = charter.land_name
	_capital.placeholder_text = "Name of the capital city"
	_picture = Flag.new(flag, 190)
	_go = UI.button("", _submit, "Primary")
	_go.name = "Go"
	var form := UI.column([
		UI.row([Icons.icon("profile", UI.GOLD, 34), UI.label("Nation founding charter", "Heading")], 12), HSeparator.new(),
		UI.label("COUNTRY NAME", "Section"), field("goals", _name), UI.label("CAPITAL CITY", "Section"), field("star", _capital),
		UI.label("FLAG", "Section"), UI.row([_picture, UI.grow(_options)], 18),
		UI.label("FOCUS", "Section"), UI.label("Only suggests goals. It gives no bonus and no penalty.", "Muted", true)], 9)
	var cards := UI.row([], 10)
	for id in FOCUSES:
		var about := UI.label(FOCUSES[id][1], "Small", true)
		var inside := UI.column([UI.row([Icons.icon({"food": "wheat", "industry": "factory", "trade": "trade"}[id], UI.AMBER, 24), UI.label(FOCUSES[id][0], "Strong")], 8), about], 4)
		cards.add_child(UI.grow(UI.tile(inside, _set_focus.bind(id), "focus_" + id, false, 88)))
	form.add_child(cards)
	var side := UI.panel(UI.column([UI.scroll(form), _error, _go], 10))
	side.get_child(0).get_child(0).size_flags_vertical = SIZE_EXPAND_FILL
	put(side, PRESET_RIGHT_WIDE, -600, 64, -10, -10)
	_set_focus(focus)
	_fill_flag()
	_changed()
	_name.grab_focus()
	_name.select_all()


func _set_focus(id: String) -> void:
	focus = id
	for other in FOCUSES:
		find_child("focus_" + other, true, false).theme_type_variation = "Chosen" if other == id else "Button"


func _fill_flag() -> void:
	_picture.flag = flag
	UI.clear(_options)
	var turn := func(field: String, list: Array):
		flag[field] = list[(list.find(flag[field]) + 1) % list.size()]
		_fill_flag()
	_options.add_child(UI.row([
		UI.grow(UI.button("Pattern: " + flag.pattern, turn.bind("pattern", Flag.PATTERNS))),
		UI.grow(UI.button("Emblem: " + flag.emblem, turn.bind("emblem", Flag.EMBLEMS)))], 8))
	var roles := UI.row([], 6)
	for n in 3:
		roles.add_child(UI.grow(UI.button(["First color", "Second color", "Emblem"][n], func():
			_color_role = n
			_fill_flag(), "Chosen" if n == _color_role else "Button")))
	_options.add_child(roles)
	var swatches := HFlowContainer.new()
	for color in COLORS:
		var b := UI.button("", func():
			flag.colors[_color_role] = color
			_fill_flag())
		b.custom_minimum_size = Vector2(25, 25)
		b.tooltip_text = color
		for state in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(state, UI.box(Color(color), UI.TEAL if flag.colors[_color_role] == color else UI.LINE, 3 if flag.colors[_color_role] == color else 1, 4, 0))
		swatches.add_child(b)
	_options.add_child(swatches)


func _changed() -> void:
	_asked = false
	_error.text = ""
	_go.text = "FOUND " + (_name.text.strip_edges() if _name.text.strip_edges() else "your country").to_upper()
	_go.disabled = _name.text.strip_edges().length() < 3 or _capital.text.strip_edges().length() < 3


func _submit() -> void:
	if not _asked:
		_asked = true
		_error.text = "You can lead only one country on this planet, and this choice is final."
		_go.text = "YES, FOUND " + _name.text.strip_edges().to_upper()
		return
	_go.disabled = true
	_back.disabled = true
	_go.text = "FOUNDING…"
	_error.text = ""
	var body := {"country_name": _name.text, "capital_name": _capital.text, "flag": flag, "focus": focus}
	var path := "planets/%s/charters/%d/claim" % [args.planet.id, charter.slot]
	var reply: Dictionary = await app.api.post(path, body, {"Idempotency-Key": _key})
	var problem: String = reply.message
	if reply.ok or reply.code == "DUPLICATE_CHARTER":  # an earlier try may have worked although its answer was lost
		problem = await app.load_player()
		for own in app.countries:
			if problem == "" and own.planet_id == args.planet.id:
				app.go("overview", {"country": own})
				return
	if not is_inside_tree():
		return
	_back.disabled = false
	_go.disabled = false
	if reply.code == "CHARTER_UNAVAILABLE":
		app.go("map", {"planet": args.planet})
		app.say("Another player was faster and leads this country now. Nothing was lost. Please choose another one.")
		return
	_changed()
	_error.text = problem
	_asked = true
	_go.text = "TRY AGAIN"
