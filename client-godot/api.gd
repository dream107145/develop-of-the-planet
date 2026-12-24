extends Node
## Everything that talks to the server. The client never calculates money, goods or ownership.

signal planet_changed(about: Array)  # "all", "own" or "market"; see the server's events.py
signal session_ended
signal live_changed(on: bool)

const SPACING := 0.5  # seconds between two reports: after a break the planet makes many hours at once
const FILE := "user://session.dat"
var server := "http://127.0.0.1:8765"
var token := ""
var remember := true
var live := false
var _socket: WebSocketPeer
var _planet := ""
var _country := ""
var _greeted := false
var _retry := 0.0
var _news := {}  # what has changed since the last report
var _quiet := 0.0  # seconds until the next one


func load_session() -> void:
	var f := FileAccess.open_encrypted_with_pass(FILE, FileAccess.READ, OS.get_unique_id()) if FileAccess.file_exists(FILE) else null
	if f:
		var saved: Variant = JSON.parse_string(f.get_as_text())
		if saved is Dictionary and saved.get("server") == server:  # never send a token to another server
			token = saved.token


func set_token(value: String) -> void:
	token = value
	if token and remember:
		var f := FileAccess.open_encrypted_with_pass(FILE, FileAccess.WRITE, OS.get_unique_id())
		if f:
			f.store_string(JSON.stringify({"server": server, "token": token}))
	elif FileAccess.file_exists(FILE):
		DirAccess.remove_absolute(ProjectSettings.globalize_path(FILE))
	if not token:
		watch("")


## Returns {ok, status, data, code, message}. A status of 0 means that no answer arrived.
func send(method: int, path: String, body: Variant = null, extra := {}) -> Dictionary:
	if not safe(server):
		return _failed(0, "INSECURE", "Remote servers must use https.")
	var http := HTTPRequest.new()
	http.timeout = 15
	http.use_threads = true  # otherwise every step of a request waits for the next frame
	add_child(http)
	var headers := PackedStringArray(["Content-Type: application/json"])
	if token:
		headers.append("Authorization: Bearer " + token)
	for key in extra:
		headers.append("%s: %s" % [key, extra[key]])
	var used := token
	var error := http.request(server + "/api/v1/" + path, headers, method, "" if body == null else JSON.stringify(body))
	if error != OK:
		http.queue_free()
		return _failed(0, "OFFLINE", "The server address is not valid.")
	var reply: Array = await http.request_completed
	http.queue_free()
	if reply[0] != HTTPRequest.RESULT_SUCCESS:
		return _failed(0, "OFFLINE", "The server did not answer. Check your connection and try again.")
	var data: Variant = JSON.parse_string(reply[3].get_string_from_utf8()) if reply[3].size() else {}
	if reply[1] >= 200 and reply[1] < 300 and data is Dictionary:
		return {"ok": true, "status": reply[1], "data": data, "code": "", "message": ""}
	var problem: Dictionary = data.get("error", {}) if data is Dictionary else {}
	if reply[1] == 401 and used and used == token:
		set_token("")
		session_ended.emit()
	return _failed(reply[1], problem.get("code", "INTERNAL"), problem.get("message", "The server could not do that."))


func fetch(path: String) -> Dictionary:
	var reply: Dictionary = await send(HTTPClient.METHOD_GET, path)
	for wait in [1.0, 2.0, 4.0]:  # the server asks for patience
		if reply.status != 429 or not is_inside_tree():
			break
		await get_tree().create_timer(wait).timeout
		reply = await send(HTTPClient.METHOD_GET, path)
	return reply


func post(path: String, body: Variant = null, extra := {}) -> Dictionary:
	return await send(HTTPClient.METHOD_POST, path, body, extra)


static func safe(address: String) -> bool:
	if address.begins_with("https://"):
		return true
	var local := RegEx.create_from_string("^http://(127\\.0\\.0\\.1|localhost)(:\\d+)?$")
	return local.search(address) != null


func _failed(status: int, code: String, message: String) -> Dictionary:
	return {"ok": false, "status": status, "data": {}, "code": code, "message": message}


## Follow one planet's changes, reconnecting as needed. An empty id stops.
## With the player's own country, only what concerns it is reported.
func watch(planet: String, country := "") -> void:
	if planet == _planet and country == _country:
		return
	_planet = planet
	_country = country
	_retry = 0.0
	_news = {}
	_quiet = 0.0
	if _socket:
		_socket.close()
	_socket = null
	_set_live(false)


func _set_live(on: bool) -> void:
	if live != on:
		live = on
		live_changed.emit(on)


func _process(delta: float) -> void:
	if not _planet or not token:
		return
	if _socket == null:
		_retry -= delta
		if _retry <= 0 and safe(server):
			_retry = 3.0
			_greeted = false
			_socket = WebSocketPeer.new()
			_socket.heartbeat_interval = 20.0
			if _socket.connect_to_url(server.replace("http", "ws") + "/api/v1/events") != OK:
				_socket = null
		return
	_quiet -= delta
	_socket.poll()
	match _socket.get_ready_state():
		WebSocketPeer.STATE_OPEN:
			if not _greeted:
				_greeted = true
				_socket.send_text(JSON.stringify({"token": token, "planet": _planet, "country": _country}))
			while _socket.get_available_packet_count():
				var message: Variant = JSON.parse_string(_socket.get_packet().get_string_from_utf8())
				for what in message.get("about", ["all"]) if message is Dictionary else ["all"]:
					_news[what] = true
			if _news and _quiet <= 0:  # the first message after connecting also lands here, so nothing missed stays missed
				_set_live(true)
				_quiet = SPACING
				var news := _news.keys()
				_news = {}
				planet_changed.emit(news)
		WebSocketPeer.STATE_CLOSED:
			_socket = null
			_set_live(false)
