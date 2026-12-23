shader_type canvas_item;
// Rivers and lakes. UV.x runs from bank to bank, UV.y along the water; COLOR holds the way to the bank, where the bank starts, and how much shows.
#include "noise.gdshaderinc"
uniform float zoom = 1.0;
uniform float moving = 1.0;
varying vec2 place;

void vertex() {
	vec2 aside = (COLOR.rg * 255.0 - 127.0) / 127.0;
	place = VERTEX;
	VERTEX += aside * 0.55 / zoom; // never thinner than about a pixel
}

void fragment() {
	float across = abs(UV.x * 2.0 - 1.0) + 0.10 * (noise(place * 0.6 + 500.0) - 0.5);
	float bank = COLOR.b;
	float water = 1.0 - smoothstep(bank - 0.08, bank, across);
	vec3 color = mix(vec3(0.11, 0.33, 0.40), vec3(0.055, 0.215, 0.315), 1.0 - across * across);
	float t = TIME * moving;
	float close = smoothstep(1.2, 3.0, zoom);
	color += close * 0.22 * (noise(vec2(UV.x * 7.0, UV.y * 0.35 - t * 0.7)) * noise(vec2(UV.x * 15.0, UV.y * 0.9 - t)) - 0.22);
	vec3 rim = mix(vec3(0.42, 0.38, 0.24), vec3(0.22, 0.31, 0.13), noise(place * 0.3 + 500.0));
	COLOR = vec4(mix(rim, color, water), COLOR.a * (1.0 - smoothstep(bank, 1.0, across)));
}
