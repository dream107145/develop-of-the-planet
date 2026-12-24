extends Node
## Plays the whole first visit through the real buttons and saves a picture of every screen.
## Run by server/tests/test_client.py: godot --path client-godot res://tests/tour.tscn -- SERVER OUTPUT_FOLDER

const UI := preload("res://ui.gd")
var app: Control
var out := ""


func _ready() -> void:
	var given := OS.get_cmdline_user_args()
	out = given[1]
	app = load("res://main.tscn").instantiate()
	# The test gives this run its own folder for saved files, so the real ones are never touched.
	app.api.server = given[0]
	app.documents = out
	add_child(app)
	var only: Array = Array(given[2].split(",")) if given.size() > 2 else []  # while developing
	var steps := FileAccess.open(out + "/steps.txt", FileAccess.WRITE)
	for step in [_menu, _register, _practice, _planets, _look, _beaten, _found, _dashboard, _build, _upgrade, _economy, _trade, _contracts, _people, _restart, _live, _goals, _rankings, _policies, _autopilot, _town, _crisis, _large_text, _second_planet, _come_back, _closed]:
		if not only and step == _closed:
			continue  # needs a server that only takes people with an invitation
		if only and step.get_method().trim_prefix("_") not in only:
			continue
		var problem: String = await step.call()
		steps.store_line("%s: %s" % [step.get_method(), problem if problem else "ok"])
		steps.flush()
		if problem:
			await shot("failed")
			get_tree().quit(1)
			return
	if only:
		app.go("menu")  # close the country screen first, as the full tour does
		await get_tree().process_frame
	await get_tree().process_frame
	get_tree().quit(0)


func until(ready: Callable, seconds := 15.0) -> bool:
	var end := Time.get_ticks_msec() + seconds * 1000
	while Time.get_ticks_msec() < end:
		if ready.call():
			return true
		await get_tree().process_frame
	return false


func shot(name: String) -> void:
	await get_tree().create_timer(0.9).timeout
	await RenderingServer.frame_post_draw
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out, name])


func find(name: String) -> Button:
	return app.screen.find_child(name, true, false) as Button


func press(name: String) -> bool:
	if not await until(func(): return find(name) != null and not find(name).disabled and find(name).is_visible_in_tree()):
		return false
	find(name).pressed.emit()
	return true


func at(name: String) -> bool:
	return await until(func(): return app.screen_name == name)


func text() -> String:
	var all := ""
	for l in app.screen.find_children("*", "Label", true, false):
		all += l.text + "\n"
	return all


func _menu() -> String:
	if not await until(func(): return app.globes.size() > 0):
		return "the menu never showed the planet"
	await until(func(): return WorkerThreadPool.is_task_completed(app._saving))
	var drawn: Dictionary = app.globes
	app.globes = {}
	app._open_globes()  # as at the next start
	if app.globes.keys() != drawn.keys() or app.globes.values()[0].get_size() != drawn.values()[0].get_size():
		return "the planet's picture was not kept for the next start"
	await shot("01_menu")
	return "" if await press("Start") and await at("login") else "could not open the sign-in screen"


func _register() -> String:
	await shot("02_login")
	app.screen._email.text = "tour@example.com"
	app.screen._password.text = "not the password"
	app.screen._submit()
	if not await until(func(): return app.screen._error.text != ""):
		return "a wrong password gave no message"
	app.screen._mode("new")
	app.screen._name.text = "Tour Guide"
	app.screen._email.text = "tour@example.com"
	app.screen._password.text = "a long password"
	await shot("02_register")
	await press("Go")
	return "" if await at("practice") else "registering failed: " + app.screen._error.text


## The whole tutorial, always using the control that the gold frame points at.
func _practice() -> String:
	await until(func(): return find("StartPractice") != null)
	await shot("50_practice")
	await press("StartPractice")
	if not await at("overview") or not await until(func(): return app.screen.coach != null and app.screen.coach.visible, 30):
		return "the practice planet did not open"
	await shot("50_task1")
	var pictures := {2: "Confirm", 3: "Answers", 4: "ConfirmOrder", 5: "AutopilotOn"}
	for n in 40:
		var coach: Control = app.screen.coach
		if coach.state.finished:
			break
		if n == 6 and coach.state.step == 2 and not coach.state.building:
			return "the farm is not being built"
		if coach.state.step == 3 and app.screen.section_name == "recovery":
			if not "Consumer workshop" in text() or not "fuel" in text():
				return "the page does not name the cause"
			await press("AnswerWorkers")
			if not "there is enough of that" in text():
				return "a wrong answer is not explained"
			await shot("50_task3")
			await press("AnswerFuel")
			await until(func(): return coach.state.step == 4)
			continue
		if not await until(func(): return coach._target != null and is_instance_valid(coach._target) and not coach._target.disabled and coach._target.is_visible_in_tree()):
			return "task %d does not show what to do" % coach.state.step
		var id: String = coach._target.name
		if id == pictures.get(int(coach.state.step)):
			await shot("50_task%d" % coach.state.step)
			if not app.get_global_rect().encloses(coach._target.get_global_rect()):
				return "%s is not on the screen" % id
		var before := [coach.state.step, id]
		if is_instance_valid(coach._target):
			coach._target.pressed.emit()
		if not await until(func(): return coach.state.finished or (is_instance_valid(coach._target) and [coach.state.step, String(coach._target.name)] != before) or (coach.state.step == 3 and app.screen.section_name == "recovery")):
			return "nothing followed after " + id
	if not app.screen.coach.state.finished:
		return "the tutorial does not end"
	await shot("50_finished")
	await press("Finish")
	return "" if await at("planets") else "the tutorial does not lead to the real planet"


func _planets() -> String:
	await until(func(): return find("Enter") != null)
	await shot("03_planets")
	return "" if await press("Enter") and await at("map") else "could not enter the planet"


func _look() -> String:
	if not await press("CompareAll"):
		return "no countries to compare"
	await shot("04_map")
	app.screen.compared = []
	app.screen._fill_compare()
	var map: Control = app.screen._map
	app.screen.choose(int(app.screen.charters.filter(func(c): return c.claimed and c.country.computer)[0].slot))
	if not "No person leads this country" in text():
		return "a computer-run country is not labelled"
	await get_tree().create_timer(0.8).timeout
	await shot("05_computer_country")
	app.screen.choose(-1)
	var key := InputEventKey.new()
	key.pressed = true
	key.keycode = KEY_RIGHT
	map._gui_input(key)
	var first: int = app.screen.chosen
	map._gui_input(key)
	if first < 0 or app.screen.chosen == first:
		return "the arrow keys do not choose countries"
	map.show_all()
	await get_tree().create_timer(0.8).timeout
	await shot("04_whole_planet")
	var bad: String = await _wheel(map)
	if bad:
		return bad
	map.show_all()
	await get_tree().create_timer(0.8).timeout
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	var free: Array = app.screen.charters.filter(func(c): return not c.claimed)
	click.position = map.screen_center(int(free[0].slot))
	for down in [true, false]:
		click.pressed = down
		map._gui_input(click)
	if app.screen.chosen != int(free[0].slot):
		return "clicking the map did not choose the country"
	await shot("05_country")
	return "" if await press("Claim") and await at("create") else "could not choose the country"


## Scroll from the whole planet down to single trees, drag, and jump with the small map.
func _wheel(map: Control) -> String:
	var world: Node2D = map.world
	if world.relief.rivers.size() < 20 or world.relief.lakes.is_empty() or world.relief.volcanoes.is_empty():
		return "the planet has no rivers, lakes or volcanoes"
	for river in world.relief.rivers:
		if river.to_sea and world.relief.is_land(river.points[-1]):
			return "a river to the sea ends on land"
	var far: float = map._zoom
	var spot: Vector2 = map.screen_center(20)
	var wheel := InputEventMouseButton.new()
	wheel.button_index = MOUSE_BUTTON_WHEEL_UP
	wheel.pressed = true
	wheel.position = spot
	for turn in 9:
		map._gui_input(wheel)
	await until(func(): return map._zoom_to == 0.0)
	if map._zoom < far * 8:
		return "the wheel does not zoom in"
	if map.screen_center(20).distance_to(spot) > 30:
		return "the place under the mouse moves away while zooming"
	await until(func(): return world._waiting.is_empty())
	if not world._trees.values().any(func(t): return t.visible and t.multimesh.instance_count > 0):
		return "no trees up close"
	await shot("04_zoomed_in")
	for turn in 9:
		map._gui_input(wheel)
	await until(func(): return map._zoom_to == 0.0)
	if map._zoom != map.CLOSEST:
		return "the wheel does not reach the ground"
	await until(func(): return world._grass_wanted.is_empty())
	await shot("04_ground")
	var small: Control = app.screen.find_child("SmallMap", true, false)
	var jump := InputEventMouseButton.new()
	jump.button_index = MOUSE_BUTTON_LEFT
	jump.pressed = true
	jump.position = small.size / 2
	small._gui_input(jump)
	if map.in_view().get_center().distance_to(Vector2(world.data.width, world.data.height) / 2) > 200:
		return "the small map does not lead anywhere"
	await press("HidePanel")
	if app.screen._side.visible:
		return "the panel cannot be hidden"
	await press("HidePanel")
	return ""


## Another player takes the country while the form is still open.
func _beaten() -> String:
	app.screen._capital.text = "Too Late"
	app.screen._changed()
	if not await ask("take_country", str(int(app.screen.charter.slot))):
		return "the other player did not claim"
	await press("Go")
	await press("Go")
	if not await at("map") or not "Another player was faster" in app._notice.text:
		return "losing the race was not explained"
	await get_tree().process_frame
	if app._notice_box.size.y > 160 or not app.get_rect().encloses(app._notice_box.get_rect()):
		return "the message covers the screen"
	await until(func(): return not app.screen.charters.is_empty())
	await shot("06_too_late")
	app.screen.choose(int(app.screen.charters.filter(func(c): return not c.claimed)[3].slot))
	return "" if await press("Claim") and await at("create") else "could not choose another country"


func _found() -> String:
	app.screen._name.text = "Northhaven"
	app.screen._capital.text = "Port Haven"
	app.screen._changed()
	await shot("06_create")
	await press("Go")
	if app.screen_name != "create":
		return "the country was founded without asking for confirmation"
	await press("Go")
	return "" if await at("overview") else "claiming failed: " + app.screen._error.text


func _dashboard() -> String:
	if not await until(func(): return "120,000,000 C" in text()):
		return "the treasury is not shown"
	for word in ["60,000,000 C", "40,000,000 C", "3.0 days", "Northhaven", "Port Haven", "1,000,000"]:
		if not word in text():
			return "missing on the dashboard: " + word
	var side: Rect2 = app.screen._side.get_global_rect()
	if side.size.x < 400 or not app.get_global_rect().encloses(side):
		return "the panel is not on the screen"
	await shot("08_overview")
	await press("HidePanel")
	if app.screen._side.visible or app.screen._map.inset.z:
		return "the panel does not close"
	await shot("08_whole_map")
	await press("Nav_Overview")
	if not app.screen._side.visible:
		return "the panel does not open again"
	return "" if await until(func(): return app.api.live) else "no live connection"


func click_plot(n: int) -> void:
	var map: Control = app.screen._map
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.position = map.world.position + app.screen.plots.place(n) * map._zoom
	for down in [true, false]:
		click.pressed = down
		map._gui_input(click)


## Choose, preview, place, confirm, watch progress, cancel.
func _build() -> String:
	await press("Nav_Build")
	await shot("12_catalog")
	if not find("Pick_quarry").disabled or not "Needs civilization stage 2" in text():
		return "a locked building does not say why"
	await press("Pick_farm")
	if not await until(func(): return find("Confirm") != null and not find("Confirm").disabled):
		return "no price for a farm"
	click_plot(80)
	if not await until(func(): return "Plot 81" in text() and find("Confirm") != null):
		return "a click on the map does not choose the plot"
	if not app.screen._side.get_global_rect().encloses(find("Confirm").get_global_rect()):
		return "the button to build is hidden"
	await shot("13_placement")
	await press("Confirm")
	if not await until(func(): return "0 of 4 hours" in text()):
		return "the project is not shown"
	if app.screen.state.money_minor.companies != 5880000000.0:
		return "the farm did not cost 1,200,000 C"
	await press("Catalog")
	await press("Pick_clinic")
	await press("Confirm")
	if not await until(func(): return "paid" in text() or "0 of 6 hours" in text()):
		return "the clinic is not shown"
	if not await ask("pass_time", "2") or not await until(func(): return "2 of 4 hours" in text()):
		return "progress does not follow the clock"
	await shot("14_projects")
	var clinic := int(app.screen.state.projects[1].id)
	await press("Cancel%d" % clinic)
	await press("Cancel%d" % clinic)
	if not await until(func(): return app.screen.state.projects.size() == 1):
		return "cancelling did not work"
	if app.screen.plots.spot(80).level != -1:
		return "the farm is not on its plot"
	return ""


## Click on the land, away from the plots.
func click_land(place: Vector2) -> void:
	var map: Control = app.screen._map
	map._aim(place, 1.2)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.position = map.world.position + place * map._zoom
	for down in [true, false]:
		click.pressed = down
		map._gui_input(click)


## Found a new town far from the capital, wait for it and build there.
func _town() -> String:
	await press("Nav_Build")
	await press("Catalog")
	await press("NewTown")
	await shot("38_new_town")
	var section: RefCounted = app.screen.section
	var center: Vector2 = app.screen.plots.center
	click_land(center + Vector2(120, 0))
	if not await until(func(): return "too close to the capital" in text()):
		return "a town in the capital is not refused"
	var found := false
	for n in 60:
		var at := center + Vector2.from_angle(n * 0.7) * Vector2(1, 0.56) * (760 + 25 * n)
		click_land(at)
		if not await until(func(): return not section.preview.is_empty()):
			return "no answer about the land"
		if not section.preview.has("refused") and section.preview.problem == null:
			found = true
			break
	if not found:
		return "no land for a town"
	await shot("38_site")
	var before: float = app.screen.state.money_minor.treasury
	await press("Confirm")
	if not await until(func(): return app.screen.state.towns.size() == 1 and "New town" in text()):
		return "the town is not shown among the projects"
	if before - app.screen.state.money_minor.treasury != 500000000.0:
		return "the town did not cost 5,000,000 C"
	await shot("38_works")
	for n in 6:  # the builders may be busy with other work first
		if app.screen.state.towns[0].project == null:
			break
		await ask("pass_time", "12")
		await until(func(): return app.screen.state.towns[0].project == null, 6)
	if app.screen.plots.towns.size() != 2:
		return "the town was not finished"
	await press("Catalog")
	await press("Town1")
	await press("Pick_farm")
	if not await until(func(): return "Plot 1 in " in text() and find("Confirm") != null and not find("Confirm").disabled):
		return "the farm is not placed in the new town"
	await press("Confirm")
	if not await until(func(): return app.screen.plots.spot(1000).get("type") == "farm"):
		return "the farm does not stand in the new town"
	await shot("38_town")
	return ""


## An upgrade must be visible on the map (exit gate). Stage 3 is set by the test; reaching it takes days.
func _upgrade() -> String:
	click_plot(0)
	if not await until(func(): return "Upgrades to level 2 open at civilization stage 3" in text()):
		return "a locked upgrade does not say why"
	await ask("stage_three")
	await ask("pass_time", "2")
	if not await until(func(): return app.screen.plots.spot(80).get("level") == 0.0 and app.screen.state.stage == 3):
		return "the farm was not finished"
	click_plot(80)
	if not await until(func(): return find("Upgrade") != null and not find("Upgrade").disabled):
		return "no upgrade is offered"
	await shot("15_building")
	await press("Upgrade")
	if not await until(func(): return app.screen.plots.spot(80).project != null):
		return "the upgrade did not start"
	await shot("15_upgrading")
	await ask("pass_time", "1")
	if not await until(func(): return app.screen.plots.spot(80).level == 1.0 and "Level 2, on plot 81" in text()):
		return "the upgrade is not visible"
	await shot("15_upgraded")
	await press("Staff50")
	if not await until(func(): return "You set staffing to 50%" in text()):
		return "staffing did not change"
	await shot("15_staffing")
	await press("Staff100")
	await until(func(): return not "You set staffing" in text())
	await press("Nav_Overview")
	return ""


## Every account's day must add up on the screen, and a purchase must arrive.
func _economy() -> String:
	await press("Nav_Economy")
	if not await until(func(): return "Every payment between accounts" in text()):
		return "the accounts are not shown"
	for account in app.screen.section.book.accounts:
		for d in app.screen.section.book.accounts[account]:
			var sum: float = d.opening_minor
			for l in d.lines:
				sum += l.minor
			if sum != d.closing_minor or not UI.number(d.closing_minor / 100.0) in text():
				return "the day of the %s does not add up" % account
	await shot("16_accounts")
	await press("Production")
	await shot("17_production")
	await press("Stock")
	await shot("18_stock")
	await press("Buy_stone")
	await press("Lots_25")
	if not await until(func(): return find("ConfirmBuy") != null and not find("ConfirmBuy").disabled and "31,550 C" in text()):
		return "25 lots of stone should cost 30,000 + 300 + 1,250 C"
	await shot("18_buy")
	var before: float = app.screen.state.stock.stone.have_lots
	await press("ConfirmBuy")
	if not await until(func(): return "On the way: 25 lots of stone" in text()):
		return "the delivery is not shown"
	if not await ask("pass_time", "1") or not await until(func(): return app.screen.state.stock.stone.have_lots == before + 25):
		return "the stone did not arrive"
	await press("Budget")
	await shot("21_budget")
	return ""


## Buy from another country, follow the ship, then place and cancel an order of one's own.
func _trade() -> String:
	await ask("offers")
	await press("Nav_Trade")
	if not await until(func(): return find("Trade_steel") != null):
		return "the market is not shown"
	await until(func(): return not app.screen.section.data("steel").sell.is_empty())
	await shot("23_market")
	await press("Trade_steel")
	await press("Amount_50")
	if not await until(func(): return "Traded at once" in text() and find("ConfirmOrder") != null and not find("ConfirmOrder").disabled and "BUY 50 LOTS" in find("ConfirmOrder").text):
		return "50 lots of steel cannot be bought"
	var cost: float = app.screen.section.offer.total_minor
	if not UI.money(cost) in text():
		return "the full price is not shown"
	if not app.screen._side.get_global_rect().encloses(find("ConfirmOrder").get_global_rect()):
		return "the button to order is hidden"
	await shot("24_order")
	var money: float = app.screen.state.money_minor.companies
	await press("ConfirmOrder")
	if not await until(func(): return "From East Reach" in text() or "From Iron Vale" in text()):
		return "the shipment is not shown"
	if app.screen.state.money_minor.companies != money - cost:
		return "the order did not cost what was shown"
	if app.screen._map.routes.is_empty():
		return "the shipment is not on the map"
	await shot("25_shipments")
	await press("Market")
	await press("Trade_timber")
	await press("Side_sell")
	await press("Amount_5")
	if not await until(func(): return "Waits for a partner" in text() and "SELL 5 LOTS" in find("ConfirmOrder").text and not find("ConfirmOrder").disabled):
		return "timber cannot be offered"
	await press("ConfirmOrder")
	if not await until(func(): return "Sell 5 lots of timber" in text()):
		return "the open order is not shown"
	await shot("24_orders")
	await press("CancelOrder")
	if not await until(func(): return "You have no open orders" in text()):
		return "the order was not cancelled"
	var steel: float = app.screen.state.stock.steel.have_lots
	await ask("pass_time", "1")
	if not await until(func(): return absf(app.screen.state.stock.steel.have_lots - steel - 50) < 0.01):
		return "the steel did not arrive"
	if find("Nav_Messages").text == "":
		return "there is no sign of new messages"
	await press("Nav_Messages")
	if not await until(func(): return "50 lots of steel arrived from" in text()):
		return "the delivery is not in the messages"
	await shot("46_messages")
	if not await until(func(): return find("Nav_Messages").text == ""):
		return "the messages stay unread"
	await press("Nav_Overview")
	return ""


## Accept another country's offer, then make one and take it back.
func _contracts() -> String:
	await ask("contract")
	if not await until(func(): return find("Nav_Messages").text != ""):
		return "the offer is not announced"
	await press("Nav_Messages")
	if not "offers you a contract about 5 lots of iron ore a day" in text():
		return "the offer is not in the messages"
	await press("Show")
	if not await until(func(): return "OFFERS TO YOU" in text()):
		return "the message does not lead to the offer"
	await press("Accept_companies")
	if not await until(func(): return "RUNNING CONTRACTS" in text() and "0 of 3 deliveries made" in text()):
		return "the contract did not start"
	await press("NewContract")
	await press("With_14")
	await press("Contract_sell")
	await press("DayAmount_5")
	if not await until(func(): return find("SendOffer") != null and not find("SendOffer").disabled and "5,950 C" in text()):
		return "the terms are not shown"
	await shot("26_contract_offer")
	await press("SendOffer")
	if not await until(func(): return "YOUR OFFERS" in text()):
		return "the offer was not sent"
	await shot("26_contracts")
	var mine: Array = app.screen.find_children("End*", "Button", true, false).filter(func(b): return b.text == "Withdraw")
	mine[0].pressed.emit()
	if not await until(func(): return not "YOUR OFFERS" in text()):
		return "the offer was not taken back"
	await press("Nav_Overview")
	return ""


func _people() -> String:
	await press("Nav_People")
	await shot("19_jobs")
	await press("Welfare")
	await shot("20_welfare")
	if not "of 1,000,000 people" in text():
		return "the services are not shown"
	await press("Nav_Overview")
	return ""


func _restart() -> String:
	if not await ask("stop_server") or not await until(func(): return not app.api.live and not app._online, 40):
		return "a stopped server was not noticed"
	if not "Northhaven" in text() or not "WHAT NEEDS ATTENTION" in text():
		return "the last known numbers disappeared"
	await shot("08_offline")
	if not await ask("start_server") or not await until(func(): return app.api.live and app._online, 40):
		return "the client did not reconnect"
	return ""


func _large_text() -> String:
	app.text_size = 1.3
	app.save_settings()
	await press("Nav_Overview")
	await shot("11_large_overview")
	await press("Nav_Build")
	await shot("11_large_build")
	app.go("settings")
	await shot("11_large_settings")
	app.text_size = 1.0
	app.save_settings()
	return ""


## Ask the Python side to do something outside the client, and wait until it is done.
func ask(what: String, detail := "") -> bool:
	var file := FileAccess.open(out + "/ask", FileAccess.WRITE)
	file.store_string(what + " " + detail + "\n")
	file.close()
	return await until(func(): return not FileAccess.file_exists(out + "/ask"), 30)


## The planet's clock moves on by 80 hours; the open screen must follow by itself.
func _live() -> String:
	if not await ask("pass_time", "80"):
		return "time did not move"
	if not await until(func(): return app.screen.data.planet.day >= 4, 60):
		return "the dashboard did not follow the planet"
	await shot("09_after_days")
	await press("Trends")
	await shot("09_trends")
	return ""


## Goals name what is missing and lead to the place where it can be done.
func _goals() -> String:
	await press("Nav_Goals")
	if not await until(func(): return "USEFUL NEXT STEPS" in text() and "CIVILIZATION STAGES" in text()):
		return "the goals are not shown"
	await shot("29_goals")
	var steps: Array = app.screen.find_children("Step_*", "Button", true, false)
	if steps.is_empty() or steps.size() > 3:
		return "%d next steps are suggested" % steps.size()
	steps[0].pressed.emit()
	await get_tree().process_frame
	if app.screen.section_name != "build" or not app.screen.section.chosen:
		return "the suggestion does not lead to the new building"
	await shot("29_followed")
	return ""


func _rankings() -> String:
	await press("Nav_Rankings")
	if not await until(func(): return "YOUR SCORE" in text() and "Contracts and partners" in text()):
		return "the score and its parts are not shown"
	if not "Now: 0" in text() or not "Computer" in text():
		return "the rules for medals or the computers are not explained"
	var me: Dictionary = app.screen.section._mine(app.screen.section.view.divisions[0])
	var total := 0.0
	for id in me.parts:
		total += me.parts[id] * app.screen.section.view.weights[id] / 100
	if absf(total - me.values.overall) > 0.2:
		return "the parts give %.2f points, not %.2f" % [total, me.values.overall]
	await shot("28_rankings")
	await press("Board_welfare")
	await shot("28_welfare")
	await press("Growth")
	if not await until(func(): return "No country has this age now." in text()):
		return "an empty age group is not explained"
	await press("Foundation")
	await press("Profile_14")
	if not await until(func(): return "Solmark" in text() and "STORY" in text()):
		return "another country's page does not open"
	await shot("50_other_profile")
	await press("Report")
	await until(func(): return find("SendReport") != null)
	app.screen.refresh()  # an hour passes while the player writes
	await get_tree().create_timer(0.5).timeout
	await shot("51_report")
	await press("SendReport")
	if not await until(func(): return find("SendReport") == null and "A person will look" in app._notice.text):
		return "the report was not sent"
	await press("ToRankings")
	await press("Nav_Country")
	await press("Nav_Profile")
	if not await until(func(): return "Northhaven" in text() and "First upgraded building" in text() and "First trade" in text()):
		return "the own story is not complete"
	await shot("50_profile")
	return ""


func _policies() -> String:
	await press("Nav_Policies")
	await press("TaxUp5")
	await press("TaxUp1")
	if not await until(func(): return "Tax with 18%" in text()):
		return "the effect of the tax is not shown"
	await shot("22_policies")
	await press("ConfirmTax")
	if not await until(func(): return app.screen.state.policies.income_tax.next_percent == 18.0):
		return "the tax did not change"
	return "" if "Today" in text() and "12%" in text() else "today's tax changed at once"


## Take the suggested rules, change one, let two days pass, and switch it off.
func _autopilot() -> String:
	await ask("surplus")
	await press("Nav_Autopilot")
	await press("Suggest")
	if not await until(func(): return "BUY WHAT RUNS LOW" in text() and find("Remove_buy_food") != null):
		return "no rules are suggested"
	(app.screen.find_child("buy_food_low_lots", true, false) as SpinBox).value = 2500
	(app.screen.find_child("buy_food_high_lots", true, false) as SpinBox).value = 3100
	await shot("47_autopilot_draft")
	await press("AutopilotOn")
	if not await until(func(): return "The autopilot is on" in text()):
		return "the autopilot did not start"
	var kept: Array = app.screen.section.view.rules.filter(func(r): return r.kind == "buy" and r.resource == "food")
	if kept[0].low_lots != 2500 or kept[0].high_lots != 3100:
		return "the changed amounts were not saved"
	var day: int = app.screen.data.planet.day
	await ask("pass_time", "48")
	if not await until(func(): return app.screen.data.planet.day >= day + 2, 60):
		return "time did not pass"
	await shot("47_autopilot")
	await press("Nav_Messages")
	if not await until(func(): return "Autopilot: " in text()):
		return "the messages do not say what the autopilot did"
	await shot("46_autopilot_messages")
	await press("Nav_Autopilot")
	await press("AutopilotOff")
	return "" if await until(func(): return "The autopilot is off" in text()) else "it did not stop"


## No money, no food, farms switched off, and a steel mill that costs wages for nothing.
## Everything after the disaster uses only what is on the screen.
func _crisis() -> String:
	await ask("disaster")
	await ask("pass_time", "3")
	await press("Nav_Recovery")
	if not await until(func(): return "URGENT" in text() and find("Stop_steel_mill") != null):
		return "the crisis is not shown"
	if not "There is no food left. Farm: You set staffing to 0%." in text():
		return "the food shortage does not name its cause"
	await shot("48_crisis")
	await press("Stop_steel_mill")
	if not await until(func(): return app.screen.building("steel_mill").target_percent == 0.0):
		return "the steel mill still pays its workers"
	await press("Emergency_food")
	await press("Lots_100")
	await press("Pay_Publiccredit")
	if not await until(func(): return find("ConfirmBuy") != null and "BORROW AND BUY" in find("ConfirmBuy").text and not find("ConfirmBuy").disabled):
		return "an empty treasury cannot borrow for food"
	await shot("48_borrow")
	await press("ConfirmBuy")
	await until(func(): return "On the way: 100 lots of food" in text())
	await press("Production")
	await press("Chain_farm")
	await press("Staff100")
	if not await until(func(): return app.screen.building("farm").target_percent == 100.0):
		return "the farms are still closed"
	await press("Nav_Recovery")
	await press("ToTax")
	await press("TaxUp5")
	await press("TaxUp5")
	await press("ConfirmTax")
	await until(func(): return app.screen.state.policies.income_tax.next_percent == 25.0)
	var day: int = app.screen.data.planet.day
	await ask("pass_time", "120")
	if not await until(func(): return app.screen.data.planet.day >= day + 5, 60):
		return "time did not pass"
	await press("Nav_Recovery")
	await shot("48_rescued")
	for need in ["food", "water", "shelter", "power"]:
		if app.screen.data.needs_percent[need] < 99:
			return "people still lack " + need
	return "the country is still in trouble" if "URGENT" in text() else ""


## A player may lead one country on each planet.
func _second_planet() -> String:
	await ask("second_planet", "12")
	app.go("planets")
	await until(func(): return find("Enter") != null)
	for b in app.screen.find_children("*", "Button", true, false):
		if b.text.to_lower() == "terra magna":
			b.pressed.emit()
	await until(func(): return find("Enter") != null and "Terra Magna".to_lower() in find("Enter").text.to_lower())
	if not await press("Enter") or not await at("map"):
		return "could not enter the second planet"
	await until(func(): return not app.screen.charters.is_empty())
	app.screen.choose(int(app.screen.charters.filter(func(c): return not c.claimed)[0].slot))
	if not await press("Claim") or not await at("create"):
		return "a player with a country cannot choose one on another planet"
	app.screen._name.text = "Southhaven"
	app.screen._capital.text = "Port South"
	app.screen._changed()
	await press("Go")
	await press("Go")
	if not await at("overview") or app.screen.country.name != "Southhaven":
		return "the second country does not open"
	await until(func(): return "Southhaven" in text() or app.screen._map != null)
	app.go("menu")
	if not await until(func(): return find("Start2") != null):
		return "the menu does not offer the second country"
	await shot("52_two_countries")
	await press("Start2")
	return "" if await at("overview") and app.screen.country.name == "Southhaven" else "the menu opens the wrong country"


func _come_back() -> String:
	app.go("menu")
	await until(func(): return find("Start") != null)
	if not "Continue: Northhaven" in find("Start").text:
		return "the menu does not offer to continue"
	await press("Start")
	if not await at("overview"):
		return "could not continue"
	app.go("map", {"planet": app.planets[0]})
	await until(func(): return app.screen._map != null and not app.screen.charters.is_empty())
	if not await until(func(): return not app.screen._plots._spots.is_empty()):
		return "the planet map does not show the player's buildings"
	await get_tree().create_timer(0.8).timeout
	await shot("10_map_after")
	app.screen._map.focus_on(app.screen._map.mine, 0.9)
	await get_tree().create_timer(0.8).timeout
	await shot("10_map_my_country")
	app.screen.choose(int(app.screen.charters.filter(func(c): return c.claimed and c.country.computer)[0].slot))
	await press("Records")
	if not await until(func(): return "RECORDS" in text() and "Best welfare" in text()):
		return "the map does not show a country's records"
	await shot("10_map_records")
	var saved := await _saved_token()
	if saved != app.api.token:
		return "the session was not kept for the next start"
	if app.api.token in FileAccess.get_file_as_bytes(app.api.FILE).get_string_from_ascii():
		return "the session is stored as plain text"
	app.sign_out()
	await until(func(): return app.api.token == "" and app.screen_name == "menu")
	if await _saved_token():
		return "signing out left the session on the computer"
	return "" if app.countries.is_empty() else "signing out left the country behind"


## What a fresh start of the game would find.
func _saved_token() -> String:
	var fresh: Node = load("res://api.gd").new()
	fresh.server = app.api.server
	fresh.load_session()
	var token: String = fresh.token
	fresh.server = "https://other.example"
	fresh.token = ""
	fresh.load_session()
	var leaked: String = fresh.token
	fresh.free()
	return "sent to another server" if leaked else token


## Ask the test for something and wait for its answer.
func ask_for(what: String) -> String:
	var told := out + "/told"
	if FileAccess.file_exists(told):
		DirAccess.remove_absolute(told)
	FileAccess.open(out + "/ask", FileAccess.WRITE).store_string(what + "\n")
	await until(func(): return FileAccess.file_exists(told) and FileAccess.get_file_as_string(told) != "")
	return FileAccess.get_file_as_string(told)


func mode(name: String) -> bool:
	return await until(func(): return app.screen_name == "login" and app.screen.mode == name)


## Another server than in the rest of the tour: only people with an invitation may join.
func _closed() -> String:
	const EMAIL := "guest@example.com"
	if not await until(func(): return app.invite_only and app.planets):
		return "the client does not know that this server is closed"
	app.go("login", {"mode": "new"})
	app.screen._name.text = "Guest"
	app.screen._email.text = EMAIL
	app.screen._password.text = "a long password"
	app.screen._invitation.text = "WRONG"
	await press("Go")
	if not await until(func(): return "invitation" in app.screen._error.text):
		return "a wrong invitation gave no message"
	await shot("60_invitation")
	app.screen._invitation.text = await ask_for("invitation")
	await press("Go")
	if not await mode("confirm"):
		return "the address is not checked"
	await shot("61_confirm")
	app.go("menu")
	await press("Start")
	if not await mode("confirm"):
		return "the menu does not lead back to the check"
	app.screen._code.text = await ask_for("confirm")
	await press("Go")
	if not await at("practice"):
		return "a good code does not open the game"
	await app.sign_out()
	app.go("login")
	await press("Forgot")
	app.screen._email.text = EMAIL
	await shot("62_forgot")
	await press("Go")
	if not await mode("reset"):
		return "recovery does not ask for the code"
	app.screen._code.text = await ask_for("recover")
	app.screen._password.text = "a newer password"
	await shot("63_reset")
	await press("Go")
	if not await mode("in"):
		return "the new password was not saved: " + app.screen._error.text
	var digits := await ask_for("admin")
	await press("Go")
	if not await mode("digits"):
		return "an administrator is not asked for the second step"
	await shot("64_digits")
	app.screen._code.text = digits
	await press("Go")
	if not await at("practice"):
		return "the six digits do not work: " + app.screen._error.text
	await ask_for("player")
	await app.sign_out()
	app.go("login")
	app.screen._email.text = EMAIL
	app.screen._password.text = "a newer password"
	await press("Go")
	if not await at("practice"):
		return "signing in again failed"
	await ask_for("renamed")
	app.go("menu")
	await app.load_player()
	await press("Decisions")
	if not await until(func(): return "Unkind words." in text() and find("Object") != null):
		return "the player does not learn why the name was changed"
	app.screen.find_child("Words", true, false).text = "It is a family name."
	await shot("67_decisions")
	await press("Object")
	if not await until(func(): return "You wrote: It is a family name." in text()):
		return "the objection was not sent"
	await ask_for("suspended")
	await app.load_player()
	app.go("menu")
	await press("Start")
	if not await until(func(): return app.screen_name == "decisions" and "stays on its autopilot" in text()):
		return "a suspended player does not see why"
	await shot("68_suspended")
	await ask_for("lifted")
	await app.load_player()
	app.go("settings")
	await press("SaveData")
	if not await until(func(): return FileAccess.file_exists(out + "/develop-of-the-planet-my-data.json")):
		return "the player's data was not saved"
	await shot("65_account")
	await press("DeleteAccount")
	app.screen._account.find_children("*", "LineEdit", true, false)[0].text = "a newer password"
	await shot("66_delete")
	await press("DeleteForGood")
	return "" if await at("menu") and app.api.token == "" else "the account was not deleted"
