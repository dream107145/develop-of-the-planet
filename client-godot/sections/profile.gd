extends "res://sections/section.gd"
## 50 Country profile: the player's own, or another country's public one

const Profile := preload("res://view/profile.gd")
const Report := preload("res://view/report.gd")
var slot := -1  # -1 is the player's own country
var view := {}


func enter() -> void:
	_load()


func renew() -> void:
	_load()


func leave() -> void:
	slot = -1
	view = {}


func _load() -> void:
	var wanted: int = slot if slot >= 0 else int(home.country.slot)
	var reply: Dictionary = await home.app.api.fetch("planets/%s/countries/%d/profile" % [home.country.planet_id, wanted])
	if reply.ok and home.is_inside_tree() and home.section == self:
		view = reply.data
		home.fill()


func fill() -> void:
	if view.is_empty():
		note("Loading…")
		return
	for part in Profile.parts(view):
		add(part)
	line()
	if int(view.slot) == int(home.country.slot):
		note("Other players see this page too. Your money, goods and plans stay private.")
	else:
		var back := UI.button("Back to the rankings", func(): home.open("rankings"))
		back.name = "ToRankings"
		add(back)
		if not view.computer:
			var report := UI.button("Report a name", Report.open.bind(home.app, home.country.planet_id, view), "Quiet")
			report.name = "Report"
			add(report)
