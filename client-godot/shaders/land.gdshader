shader_type canvas_item;
// Ground colour from the server's terrain cells, with invented small detail and relief shading.
#include "noise.gdshaderinc"
uniform sampler2D ground : filter_linear, repeat_disable; // alpha is the elevation
uniform vec2 extent;
varying vec2 place;

float height(vec2 q) {
	float base = texture(ground, q / extent).a;
	float ridge = 1.0 - abs(2.0 * fbm(q * 0.022) - 1.0);
	return base * (0.35 + 1.1 * ridge) + 0.10 * fbm(q * 0.035);
}

void vertex() {
	place = VERTEX;
}

void fragment() {
	vec2 bent = place + 46.0 * (vec2(fbm(place * 0.018), fbm(place * 0.018 + 50.0)) - 0.5);
	vec4 g = texture(ground, bent / extent);
	float slope = height(place + vec2(5.0)) - height(place - vec2(5.0));
	float light = clamp(1.0 + slope * 3.4, 0.45, 1.5);
	float speckle = fbm(place * 0.11);
	vec3 c = g.rgb * mix(0.78, 1.10, speckle);
	c = mix(c, vec3(0.93, 0.95, 0.97), smoothstep(0.72, 1.0, height(place)) * 0.55);
	COLOR = vec4(c * light, 1.0);
}
