extends Node2D
## Draws the pictures of trees, stones and small plants once. Light comes from the top left.

const TILE := 128
enum {FIR, FIR_TALL, FIR_SNOW, OAK, OAK_DARK, BIRCH, PALM, ACACIA, CACTUS, ROCK, ROCK_SAND, BUSH, TUFT, FLOWERS, DRY_TUFT, PEBBLES,
	JUNGLE, KAPOK, BAMBOO, FERN, WILLOW, DEAD, LARCH, REEDS, AGAVE, HEATHER, LOG, RED_ROCK, ICE, MUSHROOMS, BOULDERS, AUTUMN}
const SMALL := [BUSH, TUFT, FLOWERS, DRY_TUFT, PEBBLES, FERN, REEDS, AGAVE, HEATHER, LOG, MUSHROOMS]
var _dice := RandomNumberGenerator.new()
var _tile := 0


func _draw() -> void:
	_dice.seed = 11
	for n in 32:
		_tile = n
		draw_set_transform(transform_of(Vector2.ZERO))
		if n not in SMALL:
			_shadow(30.0 if n not in [PALM, CACTUS] else 18.0)
		match n:
			FIR: _fir(38, 8, Color("2c5232"), false)
			FIR_TALL: _fir(30, 10, Color("24483a"), false)
			FIR_SNOW: _fir(36, 8, Color("34584a"), true)
			OAK: _crown(Vector2(64, 50), Vector2(38, 34), Color("3f6b2c"))
			OAK_DARK: _crown(Vector2(64, 48), Vector2(34, 37), Color("2f5a2c"))
			BIRCH: _crown(Vector2(64, 50), Vector2(30, 36), Color("6f8a34"))
			PALM: _palm()
			ACACIA: _crown(Vector2(64, 50), Vector2(44, 17), Color("7c8240"))
			CACTUS: _cactus()
			ROCK: _rock(Color("8b8680"))
			ROCK_SAND: _rock(Color("a9845c"))
			BUSH: _crown(Vector2(64, 88), Vector2(36, 24), Color("4a7030"), false)
			TUFT: _blades(Color("6f8f3a"), 26, false)
			FLOWERS: _blades(Color("5f8638"), 18, true)
			DRY_TUFT: _blades(Color("a8965a"), 22, false)
			JUNGLE: _crown(Vector2(64, 56), Vector2(46, 30), Color("2c6b2a"))
			KAPOK: _crown(Vector2(64, 36), Vector2(42, 24), Color("37762c"))
			BAMBOO: _bamboo()
			FERN: _fern(Color("3f8a35"))
			WILLOW: _willow()
			DEAD: _dead()
			LARCH: _fir(34, 9, Color("8a7a2c"), false)
			REEDS: _reeds()
			AGAVE: _fern(Color("6f9a7c"), 0.55)
			HEATHER: _crown(Vector2(64, 98), Vector2(30, 14), Color("7d4a72"), false)
			LOG:
				draw_line(Vector2(38, 106), Vector2(92, 98), Color("3f2e20"), 15)
				draw_line(Vector2(38, 102), Vector2(92, 94), Color("6b4f36"), 7)
				draw_circle(Vector2(92, 98), 7.5, Color("b08d62"), true, -1, true)
				draw_circle(Vector2(92, 98), 3.5, Color("8a6a45"), true, -1, true)
			RED_ROCK: _rock(Color("a85a38"))
			ICE: _rock(Color("a9cfe0"))
			MUSHROOMS:
				for k in 4:
					var foot := Vector2(44 + k * 13, 112 - (k % 2) * 7)
					draw_line(foot, foot - Vector2(0, 14), Color("e8dcc4"), 5)
					draw_circle(foot - Vector2(0, 15), 9, Color("a8322a"), true, -1, true)
					draw_circle(foot - Vector2(3, 18), 2, Color.WHITE, true, -1, true)
			BOULDERS:
				_stone(Vector2(44, 92), 22, Color("77736c"))
				_stone(Vector2(82, 88), 26, Color("8f8a80"))
				_stone(Vector2(64, 106), 17, Color("a19a8e"))
			AUTUMN: _crown(Vector2(64, 50), Vector2(34, 34), Color("a8622a"))
			PEBBLES:
				for k in 6:
					_stone(Vector2(_dice.randf_range(30, 98), _dice.randf_range(82, 110)), _dice.randf_range(6, 13), Color("918b82"))


func _shadow(wide: float) -> void:
	for k in 9:
		var part := 1.0 - k / 9.0
		draw_set_transform(transform_of(Vector2(64 + 13, 113)), 0, Vector2(1, 0.34))
		draw_circle(Vector2.ZERO, wide * part + 4, Color(0.02, 0.05, 0.03, 0.075))
	draw_set_transform(transform_of(Vector2.ZERO))


func transform_of(at: Vector2) -> Vector2:
	return Vector2(_tile % 8, floori(_tile / 8.0)) * TILE + at


func _fir(wide: float, layers: int, green: Color, snow: bool) -> void:
	draw_rect(Rect2(60, 98, 8, 16), Color("4a3524"))
	for layer in layers:
		var t := layer / float(layers)
		var y := lerpf(102, 22, t)
		var w := lerpf(wide, 8, t)
		for k in 15:
			var side := lerpf(-1, 1, k / 14.0)
			var tip := Vector2(64 + side * w, y + 7 * (1 - absf(side)) + _dice.randf_range(-3, 3))
			var tone := green.darkened(0.42 * clampf(0.5 + side * 0.7, 0, 1)).lightened(0.14 * maxf(0, -side) + 0.10 * t)
			if snow and _dice.randf() < 0.55:
				tone = Color("e4edf2").darkened(0.22 * maxf(0, side))
			draw_colored_polygon([Vector2(64 + side * w * 0.2, y - 19), tip + Vector2(4, -3), tip, tip + Vector2(-4, -3)], tone)


func _crown(middle: Vector2, half: Vector2, green: Color, trunk := true) -> void:
	if trunk:
		draw_colored_polygon([Vector2(60, 113), Vector2(62, middle.y), Vector2(67, middle.y), Vector2(69, 113)], Color("4d3a28"))
		draw_line(Vector2(64, 86), Vector2(64 - half.x * 0.4, middle.y + 6), Color("4d3a28"), 3)
		draw_line(Vector2(65, 82), Vector2(64 + half.x * 0.4, middle.y + 6), Color("3d2e20"), 3)
	for k in 150:
		var t := k / 150.0  # dark leaves first, sunny ones last
		var way := Vector2.from_angle(_dice.randf() * TAU) * sqrt(_dice.randf())
		var at := middle + way * half + Vector2(7, 7) * (0.5 - t)
		var sun := clampf(0.5 - (way.x * 0.6 + way.y * 0.8) * 0.6, 0, 1)
		var tone := green.darkened(0.55 * (1 - t)).lightened(0.30 * sun * t)
		tone.h += _dice.randf_range(-0.015, 0.015)
		draw_circle(at, _dice.randf_range(3.5, 7.5) * (1.25 - 0.6 * t), tone, true, -1, true)


func _palm() -> void:
	var last := Vector2(60, 113)
	for k in 12:
		var next := Vector2(60 + 9 * sin(k / 8.0), 113 - k * 5.4)
		draw_line(last, next, Color("7a5f3f").darkened(0.2 * (k % 2)), 6 - k * 0.2)
		last = next
	for k in 13:
		var way := Vector2.from_angle(PI + k / 12.0 * PI)
		var spine := PackedVector2Array()
		for s in 9:
			spine.append(last + way * s * 4.6 + Vector2(0, s * s * 0.52))
		var tone := Color("4f7f36").lightened(0.15 * maxf(0, -way.x)).darkened(0.25 * maxf(0, way.x))
		draw_polyline(spine, tone, 4.5, true)
		for s in range(1, 9):
			draw_line(spine[s], spine[s] + Vector2(-3, 7), tone.darkened(0.12), 2.2)
			draw_line(spine[s], spine[s] + Vector2(4, 6), tone.darkened(0.2), 2.2)


func _cactus() -> void:
	var limb := func(points: Array, wide: float):
		for k in 3:
			var tone: Color = [Color("38592f"), Color("4f7a3d"), Color("6e9850")][k]
			var line := PackedVector2Array(points.map(func(p): return p - Vector2(k * wide * 0.14, 0)))
			draw_polyline(line, tone, wide * (1 - k * 0.3), true)
			draw_circle(line[-1], wide * (1 - k * 0.3) / 2, tone, true, -1, true)
	limb.call([Vector2(64, 113), Vector2(64, 40)], 15.0)
	limb.call([Vector2(64, 84), Vector2(42, 80), Vector2(41, 58)], 10.0)
	limb.call([Vector2(64, 74), Vector2(85, 70), Vector2(86, 50)], 10.0)


func _stone(at: Vector2, r: float, grey: Color) -> void:
	var rim := PackedVector2Array()
	for k in 9:
		rim.append(at + Vector2.from_angle(k / 9.0 * TAU) * Vector2(r, r * 0.72) * _dice.randf_range(0.82, 1.1))
	draw_colored_polygon(rim, grey.darkened(0.4))
	var top := at - Vector2(r, r) * 0.18
	for k in 9:
		var side := Vector2.from_angle((k + 0.5) / 9.0 * TAU)
		draw_colored_polygon([top, rim[k], rim[(k + 1) % 9]], grey.lightened(maxf(0, -side.dot(Vector2(0.6, 0.8))) * 0.28).darkened(maxf(0, side.dot(Vector2(0.6, 0.8))) * 0.45))


func _rock(grey: Color) -> void:
	_stone(Vector2(84, 98), 18, grey)
	_stone(Vector2(56, 86), 32, grey)
	_stone(Vector2(38, 105), 12, grey)


func _blades(green: Color, count: int, flowers: bool) -> void:
	var tips := []
	for k in count:
		var foot := Vector2(_dice.randf_range(46, 82), _dice.randf_range(104, 114))
		var tip := foot + Vector2((foot.x - 64) * 0.9 + _dice.randf_range(-9, 9), -_dice.randf_range(26, 62))
		var tone := green.lightened(_dice.randf() * 0.25).darkened(_dice.randf() * 0.3)
		var middle := (foot + tip) / 2 + Vector2((64 - foot.x) * 0.25, 0)
		draw_colored_polygon([foot + Vector2(-2, 0), middle + Vector2(-1.6, 0), tip, middle + Vector2(1.6, 0), foot + Vector2(2, 0)], tone)
		tips.append(tip)
	if flowers:
		for k in 7:
			var tone: Color = [Color("f2e27a"), Color("f0f0ea"), Color("d9708a"), Color("9b7fd1")][k % 4]
			for leaf in 5:
				draw_circle(tips[k] + Vector2.from_angle(leaf / 5.0 * TAU) * 4.4, 3.4, tone, true, -1, true)
			draw_circle(tips[k], 2.6, Color("d99a2b"), true, -1, true)


func _bamboo() -> void:
	for k in 9:
		var foot := Vector2(44 + k * 5, 112 - (k % 3) * 3)
		var tip := foot + Vector2(_dice.randf_range(-12, 12), -_dice.randf_range(62, 92))
		draw_line(foot, tip, Color("7f9a3c").darkened(0.25 * (k % 2)), 3.2, true)
		for leaf in 9:
			var at := foot.lerp(tip, 0.4 + leaf / 15.0)
			draw_line(at, at + Vector2(_dice.randf_range(-15, 15), _dice.randf_range(-3, 9)), Color("5f8f32").lightened(_dice.randf() * 0.2), 2.4, true)


func _fern(green: Color, stiff := 0.0) -> void:
	for k in 13:
		var way := Vector2.from_angle(PI + (k + 0.5) / 13.0 * PI)
		var last := Vector2(64, 110)
		var tone := green.lightened(0.18 * maxf(0, -way.x)).darkened(0.28 * maxf(0, way.x))
		for s in 8:
			var next := last + way * 5.6 + Vector2(0, s * 1.15 * (1 - stiff))
			draw_line(last, next, tone, lerpf(6.0, 1.5, s / 8.0) if stiff else 2.4, true)
			if not stiff:
				var side := (next - last).orthogonal() * (1.3 - s * 0.13)
				draw_line(next, next + side, tone.lightened(0.08), 2.2, true)
				draw_line(next, next - side, tone.darkened(0.08), 2.2, true)
			last = next


func _willow() -> void:
	_crown(Vector2(64, 42), Vector2(38, 22), Color("6f8f45"))
	for k in 34:
		var top := Vector2(64 + _dice.randf_range(-40, 40), _dice.randf_range(36, 54))
		var tone := Color("7c9a4c").darkened(_dice.randf() * 0.35)
		draw_line(top, top + Vector2((top.x - 64) * 0.12, _dice.randf_range(26, 48)), tone, 2.2, true)


func _dead() -> void:
	var limb := func(from: Vector2, way: Vector2, wide: float, again: Callable):
		draw_line(from, from + way, Color("6d5d4e").darkened(0.25 * _dice.randf()), wide, true)
		if wide > 1.6:
			for turn in [-0.55, 0.45]:
				again.call(from + way, way.rotated(turn + _dice.randf_range(-0.2, 0.2)) * 0.72, wide * 0.6, again)
	limb.call(Vector2(64, 113), Vector2(1, -34), 8.0, limb)


func _reeds() -> void:
	for k in 17:
		var foot := Vector2(_dice.randf_range(38, 90), _dice.randf_range(104, 114))
		var tip := foot + Vector2(_dice.randf_range(-9, 9), -_dice.randf_range(46, 78))
		draw_line(foot, tip, Color("6d8a3a").darkened(_dice.randf() * 0.3), 2.4, true)
		if k % 3 == 0:
			draw_line(tip, tip + Vector2(0, 14), Color("5d3f25"), 6)
