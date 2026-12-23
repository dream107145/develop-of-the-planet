extends PanelContainer
## The strip at the top: the country, its most important numbers, and the time.

const UI := preload("res://ui.gd")
const Icons := preload("res://view/icons.gd")
const Flag := preload("res://view/flag.gd")
const HIGH := 54
var clock := UI.label("", "Strong")
var next := UI.label("", "Muted")  # when the numbers change again
var time := UI.row([], 4)  # buttons that move the time, on the practice planet only
var tools := UI.row([], 6)  # what the screen adds on the right
var country := UI.button("", func(): pass, "Country")
var _line := UI.row([], 22)
var _flag := UI.row([])
var _numbers := UI.row([], 26)


func _init() -> void:
	theme_type_variation = "Strip"
	country.name = "Nav_Country"
	country.icon = Icons.texture("down", 14)
	country.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	country.add_theme_constant_override("icon_max_width", 14)
	country.alignment = HORIZONTAL_ALIGNMENT_LEFT
	country.custom_minimum_size.x = 170
	var when := UI.row([Icons.icon("clock", UI.CREAM, 22), clock, next], 10)
	when.tooltip_text = "Planet time. One hour here takes one real hour. The numbers change once an hour."
	for c in [UI.row([_flag, country], 12), _numbers, UI.grow(Control.new()), VSeparator.new(), when, time, tools]:
		_line.add_child(c)
	add_child(_line)
	resized.connect(_fit)


## Large text leaves less room: first the words about the next update go, then the wide gaps.
func _fit() -> void:
	next.visible = size.x > 1430
	_line.add_theme_constant_override("separation", 22 if size.x > 1430 else 12)
	_numbers.add_theme_constant_override("separation", 26 if size.x > 1500 else 12)


## `data` is the dashboard; `money` and `stage` may be newer than it.
func fill(data: Dictionary, money: Dictionary, stage: int) -> void:
	var c: Dictionary = data.country
	UI.clear(_flag)
	_flag.add_child(Flag.new(c.flag, 44))
	country.text = c.name
	country.tooltip_text = "Capital: " + c.capital
	UI.clear(_numbers)
	var power: Variant = data.needs_percent.power
	for part in [["coins", UI.AMBER, UI.short_money(money.treasury), "Treasury: public money"], ["factory", UI.BLUE, UI.short_money(money.companies), "Money of your companies"],
			["people", UI.BLUE, UI.number(data.country.population), "People"], ["wheat", UI.AMBER, "%s days" % UI.number(data.food_reserve_days, 1), "How long the food in storage lasts"],
			["bolt", UI.AMBER, "–" if power == null else UI.number(power) + "%", "Power: share of what people need"],
			["smile", UI.AMBER, "–" if data.welfare == null else UI.number(data.welfare) + "%", "Welfare yesterday"], ["star", UI.AMBER, "Stage %d" % stage, "Civilization stage"]]:
		var item := UI.row([Icons.icon(part[0], part[1], 22), UI.label(part[2], "Strong")], 8)
		item.tooltip_text = part[3]
		for child in item.get_children():
			child.mouse_filter = MOUSE_FILTER_IGNORE
		_numbers.add_child(item)
	clock.text = "Day %d, %02d:00" % [data.planet.day, data.planet.hour]


## A round-less picture button for the right end of the strip.
static func tool(icon: String, tip: String, action: Callable, id: String, color := UI.BLUE) -> Button:
	var b := UI.button("", action, "Quiet")
	b.name = id
	b.icon = Icons.texture(icon, 20)
	b.add_theme_constant_override("icon_max_width", 20)
	b.add_theme_color_override("icon_normal_color", color)
	b.tooltip_text = tip
	return b
