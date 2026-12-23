extends RefCounted
## One area of the country screen. It fills the side panel from the last answers of the server.

const UI := preload("res://ui.gd")
const Building := preload("res://view/building.gd")
const Meter := preload("res://view/meter.gd")
const LineChart := preload("res://view/line_chart.gd")
const Deposit := preload("res://view/deposit.gd")
const WHAT := {  # what each building is for, in one sentence
	"housing_district": "Homes for 50,000 people.", "farm": "Grows food.", "water_plant": "Cleans water for homes and industry.",
	"renewable_power": "Makes power from wind and sun.", "timber_mill": "Cuts timber from forests.", "quarry": "Digs stone.",
	"iron_mine": "Digs iron ore for steel mills.", "fuel_works": "Pumps fuel for industry and transport.",
	"steel_mill": "Turns iron ore and fuel into steel.", "cement_mill": "Turns stone and fuel into cement.",
	"machine_factory": "Turns steel into machinery.", "warehouse": "Stores 5,000 more lots of goods.",
	"transport_terminal": "Handles 1,000 lots of deliveries a day.", "clinic": "Cares for 200,000 people. Uses medicine.",
	"education_center": "Teaches 200,000 people.", "medicine_lab": "Makes medicine for clinics.", "consumer_workshop": "Makes goods that people like to buy."}
var home: Control  # the country screen
var tabs: Array
var tab := ""
var wide: int


func _init(screen: Control, its_tabs: Array, its_width: int) -> void:
	home = screen
	tabs = its_tabs
	tab = tabs[0] if tabs else ""
	wide = its_width


## How wide the panel is now. An area may use less for some of its tabs.
func width() -> int:
	return wide


func add(c: Control) -> Control:
	home.panel.add_child(c)
	return c


func fill() -> void:
	pass


## Called when the player opens or leaves this area.
func enter() -> void:
	pass


func leave() -> void:
	pass


## Called after every update from the server while this area is open.
func renew() -> void:
	pass


func title(text: String, note := "") -> void:
	add(UI.row([UI.grow(UI.label(text, "Section")), UI.label(note, "Muted")]) if note else UI.label(text, "Section"))


func line() -> void:
	add(HSeparator.new())


func note(text: String, kind := "Muted") -> Label:
	return add(UI.label(text, kind, true))


func pair(name: String, value: String, tip := "", color := UI.TEXT) -> void:
	add(UI.pair(name, value, tip, color))


static func lots(value: float) -> String:
	return UI.number(value, 0 if absf(value) >= 100 or value == roundf(value) else 1) + (" lot" if value == 1 else " lots")


## "20 iron ore, 5 fuel"
static func goods(table: Dictionary) -> String:
	var parts := PackedStringArray()
	for id in table:
		if table[id]:
			parts.append(lots(table[id]) + " of " + str(id).replace("_", " "))
	return ", ".join(parts) if parts else "nothing"


static func hours(n: Variant) -> String:
	if n == null:
		return "not known"
	return "%d hour%s" % [n, "" if n == 1 else "s"]


static func share(value: float) -> String:
	return UI.number(value, 0 if value == roundf(value) else 1) + "%"


func warning(w: Dictionary, jump := true) -> void:
	var tag := UI.label({"critical": "URGENT", "warning": "WARNING", "info": "NOTE"}[w.level], "Section")
	tag.add_theme_color_override("font_color", {"critical": UI.BAD, "warning": UI.WARN, "info": UI.MUTED}[w.level])
	var head := UI.row([UI.grow(tag)])
	if jump and w.get("screen") and home.SECTIONS.has(w.screen_section):
		var b := UI.button("Fix this", func(): home.open(w.screen_section, w.screen_tab), "Quiet")
		b.name = "Fix"
		head.add_child(b)
	add(UI.panel(UI.column([head, UI.label(w.text, "", true)], 2), "Card"))
