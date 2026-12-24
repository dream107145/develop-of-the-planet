extends RefCounted
## Every icon of the game, drawn for it as small vector pictures on a 24 by 24 grid.
## S(...) parts are lines, F(...) parts are filled. Icons are white here and get their color where they are used.

const SHAPES := {
	"overview": 'F(M3 3h8v10H3zM13 3h8v6h-8zM13 11h8v10h-8zM3 15h8v6H3z)',
	"goals": 'S(M5 22V3)F(M6 3h13l-3 5 3 5H6z)',
	"build": 'S(M7 22V4M4 22h6M4 7h17M7 3L4 7M7 3l10 4M18 7v5M4 7v3M5 12l4 4M9 12l-4 4)F(M15 12h6v5h-6z)',
	"economy": 'F(M3 15h4v6H3zM10 12h4v9h-4zM17 8h4v13h-4z)S(M3 11l6-5 4 3 7-6M15.500 3H20v4.500)',
	"trade": 'S(M3 8h16M15 4l4 4-4 4M21 16H5M9 12l-4 4 4 4)',
	"people": 'F(M12 4a3.500 3.500 0 1 0 .01 0zM5 6a2.500 2.500 0 1 0 .01 0zM19 6a2.500 2.500 0 1 0 .01 0zM6.500 20v-3a5 5 0 0 1 11 0v3zM1 18v-2a4 4 0 0 1 5.500-3.500A7 7 0 0 0 5 17v1zM23 18v-2a4 4 0 0 0-5.500-3.500A7 7 0 0 1 19 17v1z)',
	"policies": 'F(M13 2l7 7-2 2-7-7zM7 8l7 7-2 2-7-7zM11.500 5.500l5 5-3 3-5-5zM3 20h11v2H3z)S(M15 13l6 6)',
	"recovery": 'S(M12 3a9 9 0 1 0 .01 0zM12 8a4 4 0 1 0 .01 0zM5.600 5.600l3.500 3.500M14.900 14.900l3.500 3.500M18.400 5.600l-3.500 3.500M9.100 14.900l-3.500 3.500)',
	"autopilot": 'S(M12 8.500a3.500 3.500 0 1 0 .01 0zM12 2v4M12 18v4M2 12h4M18 12h4M5 5l2.800 2.800M16.200 16.200L19 19M19 5l-2.800 2.800M7.800 16.200L5 19)',
	"rankings": 'F(M7 3h10v6a5 5 0 0 1-10 0zM11 13h2v5h-2zM7 18h10v3H7z)S(M7 5H3v2a4 4 0 0 0 4 4M17 5h4v2a4 4 0 0 1-4 4)',
	"globe": 'S(M12 3a9 9 0 1 0 .01 0zM3 12h18M12 3c-5 5-5 13 0 18M12 3c5 5 5 13 0 18M5 7h14M5 17h14)',
	"profile": 'F(M12 6l1.800 3.600 4 .600-2.900 2.800.700 4L12 15.200 8.400 17l.700-4-2.900-2.800 4-.600z)S(M12 2a10 10 0 1 0 .01 0z)',
	"messages": 'F(M12 3a6 6 0 0 0-6 6v5l-2 3h16l-2-3V9a6 6 0 0 0-6-6zM9.500 18.500a2.500 2.500 0 0 0 5 0z)',
	"home": 'F(M12 3L2 12h3v9h5v-6h4v6h5v-9h3z)',
	"coins": 'F(M10 3c4 0 7 1 7 2.500S14 8 10 8 3 7 3 5.500 6 3 10 3zM3 7.500C4 9 7 9.500 10 9.500s6-.500 7-2v2c0 1.500-3 2.500-7 2.500s-7-1-7-2.500zM3 11.500c1 1.500 4 2 7 2s6-.500 7-2v2c0 1.500-3 2.500-7 2.500s-7-1-7-2.500zM3 15.500c1 1.500 4 2 7 2s6-.500 7-2v2.500c0 1.500-3 2.500-7 2.500s-7-1-7-2.500zM18.500 10c1.500.500 2.500 1 2.500 2v5c0 1-1 1.700-2.500 2z)',
	"factory": 'F(M3 21V11l6 3v-3l6 3V4h4l2 17z)',
	"wheat": 'S(M4 21L15 9)F(M20 3c-3 0-5 2-5 5 3 0 5-2 5-5zM10 7c-1 2 0 4 2 5 1-2 0-4-2-5zM17 14c-2 1-4 0-5-2 2-1 4 0 5 2zM6.500 11c-1 2 0 4 2 5 1-2 0-4-2-5zM13.500 18c-2 1-4 0-5-2 2-1 4 0 5 2zM13 3c-1 2 0 4 2 5 1-2 0-4-2-5zM21 11c-2 1-4 0-5-2 2-1 4 0 5 2z)',
	"bolt": 'F(M14 2L5 13.500h6L9 22l10-12.500h-6.500z)',
	"smile": 'S(M12 3a9 9 0 1 0 .01 0zM7.500 13.500a4.700 4.700 0 0 0 9 0)F(M9 8a1.300 1.300 0 1 0 .01 0zM15 8a1.300 1.300 0 1 0 .01 0z)',
	"clock": 'S(M12 3a9 9 0 1 0 .01 0zM12 7v5.500l4 2)',
	"star": 'F(M12 2l3 6.500 7 .800-5.200 4.800 1.400 7L12 17.600 5.800 21.100l1.400-7L2 9.300l7-.800z)',
	"play": 'F(M6 3l15 9-15 9z)',
	"forward": 'F(M2 5l10 7-10 7zM12 5l10 7-10 7z)',
	"fast": 'F(M1 6l7 6-7 6zM8 6l7 6-7 6zM15 6l8 6-8 6z)',
	"close": 'S(M5 5l14 14M19 5L5 19)',
	"down": 'S(M5 9l7 7 7-7)',
	"back": 'F(M17 4L6 12l11 8z)',
	"user": 'F(M12 3a4.500 4.500 0 1 0 .01 0zM3.500 21v-2a8.500 7 0 0 1 17 0v2z)',
	"gear": 'S(M12 8.500a3.500 3.500 0 1 0 .01 0z)F(M10.500 1.500h3l.500 3 2 1 2.700-1.500 2 2L19.500 8.500l1 2 3 .500v3l-3 .500-1 2 1.500 2.500-2 2-2.700-1.500-2 1-.500 3h-3l-.500-3-2-1-2.700 1.500-2-2L4.500 16.500l-1-2-3-.500v-3l3-.500 1-2L3 6l2-2 2.700 1.500 2-1zM12 7a5 5 0 1 1-.01 0z)',
	"book": 'F(M2 4c4-1.500 7-1 9.300 1v15c-2.300-2-5.300-2.500-9.300-1zM22 4c-4-1.500-7-1-9.300 1v15c2.300-2 5.300-2.500 9.300-1z)',
	"question": 'S(M12 3a9 9 0 1 0 .01 0zM9 9.500c0-4 6-4 6 0 0 2.500-3 2-3 4.500)F(M12 16a1.200 1.200 0 1 0 .01 0z)',
	"exit": 'S(M7.500 5.500a8.500 8.500 0 1 0 9 0M12 2v10)',
	"key": 'S(M8 11a4.500 4.500 0 1 0 .01 0zM11 12.500L20 3.500M17 6.500l3 3M14.500 9l2 2)',
	"lock": 'F(M4 11h16v10H4z)S(M8 11V8a4 4 0 0 1 8 0v3)',
	"mail": 'S(M3 5h18v14H3zM3 6l9 7 9-7)',
	"warning": 'S(M12 3L2 20.500h20zM12 9v6)F(M12 16.500a1.100 1.100 0 1 0 .01 0z)',
	"check": 'S(M4 12.500l5.500 5.500L20 6.500)',
	"house": 'F(M12 3L2 11h2.500v10h15V11H22zM10 14h4v7h-4z)',
	"drop": 'F(M12 2c4 6 7 9 7 13a7 7 0 0 1-14 0c0-4 3-7 7-13z)',
	"timber": 'F(M7 12a4 4 0 1 0 .01 0zM17 12a4 4 0 1 0 .01 0zM12 3.500a4 4 0 1 0 .01 0z)',
	"stone": 'F(M3 18l2-9 6-5 7 2 3 7-2 6z)',
	"iron_ore": 'F(M2 20l3-8 5-2 3 4 1 6zM11 8l4-5 5 3 2 8-1 6h-5l-1-7z)',
	"fuel": 'F(M5 3h14v3l-1 1v4l1 1v1l-1 1v4l1 1v2H5v-2l1-1v-4l-1-1v-1l1-1V7L5 6zM12 9c-2 3-3 4-3 5.500a3 3 0 0 0 6 0C15 13 14 12 12 9z)',
	"steel": 'F(M2 8l10-5 10 3-3 2-1.500-.500-6 3 3 1L22 8.500V12l-10 6v3l-2 1V13L6 11.500V15l4 1.500v3L2 17l2-1v-5z)',
	"cement": 'F(M5 5l2-3h10l2 3-1.500 2v11L19 21H5l1.500-3V7zM9 10h6v5H9z)',
	"machinery": 'S(M12 9a3 3 0 1 0 .01 0z)F(M11 2h2l.500 3 2 1 2.500-2 1.500 1.500-1.500 2.500.800 2 3.200.500v2l-3.200.500-.800 2 1.500 2.500L18 20l-2.500-2-2 1-.500 3h-2l-.500-3-2-1L6 20l-1.500-1.500L6 16l-.800-2L2 13.500v-2L5.200 11 6 9 4.500 6.500 6 5l2.500 2 2-1zM12 7.500a4.500 4.500 0 1 1-.01 0z)',
	"medicine": 'F(M9 3h6v6h6v6h-6v6H9v-6H3V9h6z)',
	"consumer_goods": 'F(M4 8h16l1 13H3z)S(M8 10V6.500a4 4 0 0 1 8 0V10)',
	"truck": 'F(M1 6h13v10H1zM15 9h4l4 4v3h-8zM6 15a2.500 2.500 0 1 0 .01 0zM18 15a2.500 2.500 0 1 0 .01 0z)',
	"box": 'F(M12 2l9 4-9 4-9-4zM3 8l8 3.500V22l-8-4zM21 8l-8 3.500V22l8-4z)',
	"contract": 'F(M5 2h10l5 5v15H5zM8 10v1.500h9V10zM8 13.500V15h9v-1.500zM8 17v1.500h5V17z)',
	"cart": 'S(M2 4h3l2.500 11h11L21 7H6)F(M9 17.500a1.800 1.800 0 1 0 .01 0zM17 17.500a1.800 1.800 0 1 0 .01 0z)',
	"medal": 'F(M7 2h4l2 6h-3zM17 2h-4l-1 3 2 3zM12 8.500a6.500 6.500 0 1 0 .01 0z)',
	"shield": 'F(M12 2l9 3v7c0 5-4 8.500-9 10-5-1.500-9-5-9-10V5z)',
	"chain": 'F(M2 3h7v6H2zM15 3h7v6h-7zM9 15h7v6H9z)S(M5.500 9v3.500h13V9M12.500 12.500V15)',
}
const ALIAS := {"food": "wheat", "power": "bolt", "water": "drop", "shelter": "house", "steel_mill": "steel"}
static var _made := {}


static func texture(name: String, size := 24) -> Texture2D:
	name = ALIAS.get(name, name)
	var key := "%s/%d" % [name, size]
	if not _made.has(key):
		var body := ""
		for part in SHAPES.get(name, "").split(")", false):
			var path: String = part.substr(2)
			body += '<path d="%s" %s/>' % [path, 'fill="none" stroke="#fff" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"' if part[0] == "S" else 'fill="#fff" fill-rule="evenodd"']
		var picture := Image.new()
		# Twice the size, so that icons stay sharp when the text is enlarged.
		picture.load_svg_from_string('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">%s</svg>' % body, size / 12.0)
		_made[key] = ImageTexture.create_from_image(picture)
	return _made[key]


static func icon(name: String, color: Color, size := 24, tip := "") -> TextureRect:
	var t := TextureRect.new()
	t.texture = texture(name, size)
	t.modulate = color
	t.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	t.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	t.custom_minimum_size = Vector2(size, size)
	t.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	t.tooltip_text = tip
	return t
