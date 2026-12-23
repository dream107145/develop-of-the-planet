shader_type canvas_item;
// Makes the relief of the whole planet, or of the part in view with finer detail: height, forest, fields, and dry or snowy ground.
// The server decides what kind of land lies where; the shapes inside it are invented here and have no effect on play.
render_mode unshaded, blend_disabled;
#include "noise.gdshaderinc"
#include "cells.gdshaderinc"
const float S = 4.0; // large shapes are described in quarter units
uniform sampler2D cells : filter_linear, repeat_disable; // forest, desert, snow, elevation
uniform sampler2D inland : filter_linear, repeat_disable; // how far the sea is
uniform sampler2D banks : filter_linear, repeat_disable, hint_default_black; // how close a river or lake is
uniform vec2 extent;
uniform vec2 from;
uniform vec2 span;
uniform int fine = 0; // more small detail for close views
uniform vec4 volcanoes[8]; // place, radius, height, in quarter units

vec3 slopes(vec2 q) { // noise and its slope
	vec2 i = floor(q);
	vec2 f = fract(q);
	vec2 u = f * f * (3.0 - 2.0 * f);
	vec2 du = 6.0 * f * (1.0 - f);
	float a = hash(i);
	float b = hash(i + vec2(1, 0));
	float c = hash(i + vec2(0, 1));
	float d = hash(i + vec2(1, 1));
	return vec3(a + (b - a) * u.x + (c - a) * u.y + (a - b - c + d) * u.x * u.y,
		du * (vec2(b - a, c - a) + (a - b - c + d) * u.yx));
}

float worn(vec2 q) { // steep places get less small detail, like ground worn by water
	float sum = 0.0;
	float part = 0.5;
	vec2 slope = vec2(0.0);
	for (int n = 0; n < 11; n++) {
		if (n >= 8 + fine) {
			break;
		}
		vec3 s = slopes(q);
		slope += s.yz;
		sum += part * s.x / (1.0 + dot(slope, slope));
		part *= 0.5;
		q = mat2(vec2(1.6, 1.2), vec2(-1.2, 1.6)) * q + 9.0;
	}
	return sum;
}

float ridges(vec2 q) {
	float sum = 0.0;
	float part = 0.5;
	float before = 1.0;
	for (int n = 0; n < 11; n++) {
		if (n >= 8 + fine) {
			break;
		}
		float r = 1.0 - abs(2.0 * noise(q) - 1.0);
		r *= r;
		sum += part * r * before;
		before = clamp(r * 1.6, 0.0, 1.0);
		part *= 0.52;
		q = mat2(vec2(1.62, 1.18), vec2(-1.18, 1.62)) * q + 31.0;
	}
	return sum;
}

void fragment() {
	vec2 here = (from + UV * span) / S;
	vec2 size = extent / S;
	vec2 place = here + 4000.0;
	vec2 bent = here + 62.0 * (vec2(fbm(place * 0.013), fbm(place * 0.013 + 50.0)) - 0.48) + 9.0 * (vec2(noise(place * 0.11), noise(place * 0.11 + 30.0)) - 0.5);
	vec4 c = soft(cells, bent / size);
	float shore = smoothstep(0.02, 0.45, soft(inland, here / size).r);
	float hill = smoothstep(0.40, 0.57, c.a);
	float mountain = smoothstep(0.49, 0.64, c.a);
	vec2 q = place + 26.0 * vec2(fbm(place * 0.03), fbm(place * 0.03 + 9.0));
	float up = 3.0 * fbm(place * 0.02) + 1.6 * worn(place * 0.05) + hill * 26.0 * worn(q * 0.016) + mountain * (12.0 + 78.0 * ridges(q * 0.0085));
	// Table mountains with steps, in deserts
	float table = fbm(place * 0.021 + 33.0) + 0.05 * noise(place * 0.3);
	float dry = smoothstep(0.45, 0.8, c.g) * (1.0 - mountain);
	up += dry * (7.0 * smoothstep(0.535, 0.55, table) + 5.0 * smoothstep(0.575, 0.587, table) + 5.0 * smoothstep(0.615, 0.625, table));
	up *= shore;
	float hot = 0.0;
	for (int n = 0; n < 8; n++) {
		if (volcanoes[n].z > 0.0) {
			vec2 to = here - volcanoes[n].xy;
			float d = length(to) / volcanoes[n].z;
			if (d < 1.2) {
				float gully = 0.10 * noise(vec2(atan(to.y, to.x) * 7.0 + 60.0, d * 3.0)) + 0.05 * noise(place * 0.35);
				float cone = volcanoes[n].w * pow(max(0.0, 1.0 - d * (0.94 + gully)), 1.5);
				cone -= smoothstep(0.15, 0.06, d) * volcanoes[n].w * 0.34;
				up = mix(max(up, cone), cone, smoothstep(0.42, 0.2, d));
				hot = max(hot, smoothstep(0.95, 0.5, d));
			}
		}
	}
	float wet = texture(banks, here / size).r;
	up *= 1.0 - mix(0.75, 0.38, mountain) * smoothstep(0.0, 0.9, wet); // water lies in valleys
	float forest = smoothstep(0.42, 0.56, c.r + 0.75 * (fbm(place * 0.035) - 0.48) + 0.5 * (fbm(place * 0.009 + 7.0) - 0.48));
	forest *= 1.0 - smoothstep(0.60, 0.66, fbm(place * 0.06 + 21.0)); // clearings
	forest *= (1.0 - smoothstep(38.0, 52.0, up)) * (1.0 - hot);
	float grass = clamp(1.0 - c.r * 1.4 - c.g * 2.0 - c.b * 2.0 - hill * 1.6, 0.0, 1.0);
	float field = smoothstep(0.5, 0.6, fbm(place * 0.0105 + 70.0) + 0.10 * noise(place * 0.05)) * smoothstep(0.25, 0.5, grass) * (1.0 - forest) * shore * (1.0 - smoothstep(0.3, 0.6, wet));
	COLOR = vec4(up / 100.0, forest, field, 0.5 + 0.5 * (c.b - c.g));
}
