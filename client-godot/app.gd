extends Control
## Holds the shared state, switches screens and shows the server status.

const UI := preload("res://ui.gd")
const World := preload("res://view/world.gd")
const Relief := preload("res://view/relief.gd")
const FOOT := 48  # height of the strip at the bottom
const SETTINGS := "user://settings.cfg"
const GLOBES := "user://globes_2"  # another number when planets are drawn differently
const SCREENS := {
	"menu": preload("res://screens/menu.gd"), "login": preload("res://screens/login.gd"),
	"settings": preload("res://screens/settings.gd"), "planets": preload("res://screens/planets.gd"),
	"map": preload("res://screens/map.gd"), "create": preload("res://screens/create.gd"),
	"overview": preload("res://screens/overview.gd"), "practice": preload("res://screens/practice.gd"),
	"decisions": preload("res://screens/decisions.gd"),
}
var api: Node = preload("res://api.gd").new()
var persist := true  # tests turn this off
var player := {}
var countries: Array = []  # the player's own
var leading := {}  # the country that was open last; it may be the practice country
var no_practice := false  # the player skipped the tutorial since the program started
var planets: Array = []
var documents := OS.get_system_dir(OS.SYSTEM_DIR_DOCUMENTS)  # tests change this
var invite_only := false  # this server only takes people with a code
var maps := {}  # planet id -> map; a map never changes
var globes := {}  # planet id -> its picture, kept on disk for the next start
var reduced_motion := false
var text_size := 1.0
var seen := {}  # country id -> the number of the last message that was read
var screen: Control
var screen_name := ""
var _holder := Control.new()
var _status := UI.label("Connecting…")
var _dot := UI.label("●")
var _players := UI.label("")
var _ping_text := UI.label("")
var _live := UI.label("", "Muted")
var _about := UI.label("", "Muted")  # which place is open, in the middle
var _notice := UI.label("", "Strong", true)
var _notice_box: PanelContainer
var _ping_wait := 0.0
var _notice_left := 0.0
var _online := false
var _loading := {}  # planets being loaded now
var _saving := -1  # the task that writes a globe picture


func _ready() -> void:
	theme = UI.make_theme()
	get_window().min_size = Vector2i(1100, 640)
	var space := ColorRect.new()
	space.material = ShaderMaterial.new()
	space.material.shader = preload("res://shaders/space.gdshader")
	space.set_anchors_preset(PRESET_FULL_RECT)
	space.resized.connect(func(): space.material.set_shader_parameter("size", space.size))
	add_child(space)
	add_child(_holder)
	_holder.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_holder.offset_bottom = -FOOT
	_dot.add_theme_font_size_override("font_size", 24)
	var parts := UI.row([_dot, _status], 14)
	for l in [_players, _ping_text, _live]:
		var bar := UI.label("|", "Muted")
		parts.add_child(bar)
		parts.add_child(l)
		l.visibility_changed.connect(func(): bar.visible = l.visible)
		l.visible = false
	for c in [UI.grow(Control.new()), _about, UI.grow(Control.new()), _fading(110, false), UI.label("Together for a Greater Planet", "Motto"), _fading(40, true)]:
		parts.add_child(c)
	var strip := UI.panel(parts, "Strip")
	add_child(strip)
	strip.set_anchors_and_offsets_preset(PRESET_BOTTOM_WIDE)
	strip.offset_top = -FOOT
	_notice.custom_minimum_size.x = 400  # wrapped text needs a width before its height can be known
	_notice_box = UI.panel(_notice)
	_notice_box.visible = false
	_notice_box.custom_minimum_size = Vector2(440, 0)
	add_child(_notice_box)
	_notice_box.set_anchors_and_offsets_preset(PRESET_CENTER_BOTTOM)
	_notice_box.offset_bottom = -64
	_notice_box.grow_vertical = GROW_DIRECTION_BEGIN
	_notice_box.grow_horizontal = GROW_DIRECTION_BOTH
	add_child(api)
	api.session_ended.connect(func():
		forget_player()
		if screen_name not in ["menu", "login"]:
			go("login")
			say("Your session has ended. Please sign in again."))
	api.planet_changed.connect(func(about):
		if screen and screen.has_method("hear"):
			screen.hear(about)
		elif screen and screen.has_method("refresh"):
			screen.refresh())
	api.live_changed.connect(func(on):
		_show_live()
		if not on and _ping_wait < INF:
			_ping_wait = 0.0)  # find out at once whether the server is gone
	if persist:
		load_settings()
		api.load_session()
	_open_globes()
	go("menu")
	await load_player()


## A thin gold line that fades out to one side.
static func _fading(wide: float, to_right: bool) -> TextureRect:
	var colors := Gradient.new()
	colors.set_color(0, UI.GOLD if to_right else Color(UI.GOLD, 0))
	colors.set_color(1, Color(UI.GOLD, 0) if to_right else UI.GOLD)
	var picture := GradientTexture2D.new()
	picture.gradient = colors
	picture.height = 2
	var line := TextureRect.new()
	line.texture = picture
	line.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	line.custom_minimum_size = Vector2(wide, 1)
	line.size_flags_vertical = SIZE_SHRINK_CENTER
	return line


## Say in the footer which place is open.
func place(text: String) -> void:
	_about.text = text


func load_settings() -> void:
	var file := ConfigFile.new()
	if file.load(SETTINGS) == OK:
		api.server = file.get_value("client", "server", api.server)
		reduced_motion = file.get_value("client", "reduced_motion", false)
		text_size = file.get_value("client", "text_size", 1.0)
		seen = file.get_value("client", "seen", {})
		if file.get_value("client", "full_screen", false):
			get_window().mode = Window.MODE_FULLSCREEN
	get_window().content_scale_factor = text_size


func save_settings() -> void:
	get_window().content_scale_factor = text_size
	if persist:
		var file := ConfigFile.new()
		file.set_value("client", "server", api.server)
		file.set_value("client", "reduced_motion", reduced_motion)
		file.set_value("client", "text_size", text_size)
		file.set_value("client", "seen", seen)
		file.set_value("client", "full_screen", get_window().mode == Window.MODE_FULLSCREEN)
		file.save(SETTINGS)


func go(name: String, args := {}) -> void:
	_notice_box.visible = false
	if screen:
		_holder.remove_child(screen)
		screen.queue_free()
	screen_name = name
	place("")
	screen = SCREENS[name].new()
	screen.app = self
	screen.args = args
	_holder.add_child(screen)
	screen.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	if name not in ["map", "create", "overview"]:
		api.watch("")
	_show_live()


## A message goes away with the next click, so that it never hides a button for long.
func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed and _notice_left < 6.5:
		_notice_left = 0.0


func say(text: String) -> void:
	_notice.text = text
	_notice_box.visible = text != ""
	_notice_box.reset_size()
	if screen_name == "overview":  # over the map, beside the panel with its buttons
		_notice_box.set_anchors_and_offsets_preset(PRESET_BOTTOM_LEFT, PRESET_MODE_MINSIZE)
		_notice_box.offset_left = 140
		_notice_box.offset_right = 140 + _notice_box.custom_minimum_size.x
	else:
		_notice_box.set_anchors_and_offsets_preset(PRESET_CENTER_BOTTOM, PRESET_MODE_MINSIZE)
	_notice_box.offset_bottom = -64
	_notice_left = 7.0


func forget_player() -> void:
	player = {}
	countries = []
	leading = {}
	no_practice = false


## Who is signed in and what they lead. Returns "" or a message about what went wrong.
func load_player() -> String:
	if not api.token:
		forget_player()
		return ""
	var me: Dictionary = await api.fetch("me")
	if not me.ok:
		return me.message
	if not me.data.confirmed or me.data.suspended:
		player = me.data
		countries = []
		if screen_name == "menu":
			screen.fill()
		return ""
	var mine: Dictionary = await api.fetch("me/countries")
	if not mine.ok:
		return mine.message
	player = me.data
	countries = mine.data.countries
	if screen_name == "menu":
		screen.fill()
	return ""


func load_planets() -> String:
	var reply: Dictionary = await api.fetch("planets")
	if reply.ok:
		planets = reply.data.planets
		_players.text = "Players: %d" % planets.reduce(func(sum, p): return sum + p.claimed, 0)
		_players.visible = true
	return reply.message


## Pictures of planets seen before, so that the main menu can show one at once.
func _open_globes() -> void:
	for file in DirAccess.get_files_at(GLOBES) if DirAccess.dir_exists_absolute(GLOBES) else PackedStringArray():
		var picture := Image.new()
		if file.ends_with(".webp") and picture.load(GLOBES + "/" + file) == OK:
			picture.generate_mipmaps()
			globes[file.get_basename()] = ImageTexture.create_from_image(picture)


func _keep_globe(planet: String) -> void:
	if globes[planet] == null:
		return
	DirAccess.make_dir_recursive_absolute(GLOBES)
	for old in DirAccess.get_files_at(GLOBES):
		if not planets.any(func(p): return p.id == old.get_basename()):  # that planet is gone
			DirAccess.remove_absolute(GLOBES + "/" + old)
	var picture: Image = globes[planet].get_image()
	var file := "%s/%s.webp" % [GLOBES, planet.validate_filename()]
	if _saving >= 0:
		WorkerThreadPool.wait_for_task_completion(_saving)
	_saving = WorkerThreadPool.add_task(func(): picture.save_webp(file, true, 0.9))


func _fetch_map(planet: String) -> String:
	if not maps.has(planet):
		var reply: Dictionary = await api.fetch("planets/%s/map" % planet)
		if not reply.ok:
			return reply.message
		maps[planet] = reply.data
	return ""


## The picture of a planet for its globe: the finished one, or a simple one until `load_map` has drawn it.
func globe(planet: String) -> Texture2D:
	if globes.has(planet):
		return globes[planet]
	return World.sketch(maps[planet]) if await _fetch_map(planet) == "" else null


## Fetch a planet's map and draw its land, both only once.
func load_map(planet: String) -> String:
	while _loading.has(planet):  # another screen has asked for it already
		await get_tree().process_frame
	_loading[planet] = true
	var problem := await _load_map(planet)
	_loading.erase(planet)
	return problem


func _load_map(planet: String) -> String:
	var problem := await _fetch_map(planet)
	if problem:
		return problem
	if not globes.has(planet):
		globes[planet] = await World.bake(maps[planet], self)
		if planets.any(func(p): return p.id == planet):  # not a practice planet, which lives shortly
			_keep_globe(planet)
	await Relief.prepare(maps[planet], self)  # it may have made room for another planet
	return ""


func _exit_tree() -> void:
	if _saving >= 0:
		WorkerThreadPool.wait_for_task_completion(_saving)
	Relief.forget()


func sign_out() -> void:
	if api.token:
		await api.post("auth/logout")
	api.set_token("")
	forget_player()
	go("menu")


## The next sensible place for a signed-in player.
func resume() -> void:
	if not api.token:
		go("login")
	elif player and not player.confirmed:
		go("login", {"mode": "confirm"})
	elif player and player.suspended:
		go("decisions")
	elif countries:
		go("overview", {"country": countries[0]})
	elif player and not player.practiced and not no_practice:
		go("practice")
	else:
		go("planets")


func _process(delta: float) -> void:
	_notice_left -= delta
	if _notice_left < 0 and _notice_box.visible:
		_notice_box.visible = false
	_ping_wait -= delta
	if _ping_wait <= 0:
		_ping_wait = INF  # until this one is answered
		_ping()


func _ping() -> void:
	var start := Time.get_ticks_msec()
	var reply: Dictionary = await api.fetch("health")
	var was := _online
	_online = reply.ok
	if _online:
		invite_only = reply.data.get("invite_only", false)
	_ping_wait = 10.0 if _online else 2.0
	_dot.add_theme_color_override("font_color", UI.GOOD if _online else UI.BAD)
	# The first answer also waits for a connection, and a failed one only shows how long we waited.
	_ping_text.text = "Ping: %d ms" % (Time.get_ticks_msec() - start) if was and _online else ""
	_ping_text.visible = _online and _ping_text.text != ""
	_players.visible = _online and _players.text != ""
	_status.text = "Server: Online" if _online else "Server: Offline. Trying again…"
	if _online and not was and screen_name in ["menu", "planets"]:
		screen.fill()
		if api.token and player.is_empty():
			load_player()


func _show_live() -> void:
	_live.visible = screen_name in ["map", "overview"]
	_live.text = "" if screen_name not in ["map", "overview"] else "Live updates: on" if api.live else "Live updates: connecting…"
