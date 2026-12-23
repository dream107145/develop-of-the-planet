shader_type canvas_item;
// Makes the relief of a whole planet once: height, forest, fields, and dry or snowy ground.
// The server decides what kind of land lies where; the shapes inside it are invented here and have no effect on play.
render_mode unshaded, blend_disabled;
#include "noise.gdshaderinc"
uniform sampler2D cells : filter_linear, repeat_disable; // forest, desert, snow, elevation
uniform sampler2D inland : filter_linear, repeat_disable; // how far the sea is
uniform vec2 extent;

vec4 soft(sampler2D from, vec2 uv) { // cubic, so that the server's cells do not show
	vec2 size = vec2(textureSize(from, 0));
	vec2 at = uv * size - 0.5;
	vec2 f = fract(at);
	vec2 i = floor(at) + 0.5;
	vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0;
	vec2 w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
	vec2 w3 = f * f * f / 6.0;
	vec2 w2 = 1.0 - w0 - w1 - w3;
	vec2 a = w0 + w1;
	vec2 b = w2 + w3;
	vec2 low = (i - 1.0 + w1 / a) / size;
	vec2 high = (i + 1.0 + w3 / b) / size;
	return a.y * (a.x * texture(from, low) + b.x * texture(from, vec2(high.x, low.y)))
		+ b.y * (a.x * texture(from, vec2(low.x, high.y)) + b.x * texture(from, high));
}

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
	for (int n = 0; n < 9; n++) {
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
	for (int n = 0; n < 8; n++) {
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
	vec2 place = UV * extent + 4000.0;
	vec2 bent = UV * extent + 62.0 * (vec2(fbm(place * 0.013), fbm(place * 0.013 + 50.0)) - 0.48);
	vec4 c = soft(cells, bent / extent);
	float shore = smoothstep(0.02, 0.45, soft(inland, UV).r);
	float hill = smoothstep(0.40, 0.57, c.a);
	float mountain = smoothstep(0.49, 0.64, c.a);
	vec2 q = place + 26.0 * vec2(fbm(place * 0.03), fbm(place * 0.03 + 9.0));
	float up = 3.0 * fbm(place * 0.02) + hill * 26.0 * worn(q * 0.016) + mountain * (12.0 + 78.0 * ridges(q * 0.0085));
	up *= shore;
	float forest = smoothstep(0.42, 0.56, c.r + 0.75 * (fbm(place * 0.035) - 0.48) + 0.5 * (fbm(place * 0.009 + 7.0) - 0.48));
	forest *= 1.0 - smoothstep(38.0, 52.0, up);
	float grass = clamp(1.0 - c.r * 1.4 - c.g * 2.0 - c.b * 2.0 - hill * 1.6, 0.0, 1.0);
	float field = smoothstep(0.5, 0.6, fbm(place * 0.0105 + 70.0) + 0.10 * noise(place * 0.05)) * smoothstep(0.25, 0.5, grass) * (1.0 - forest) * shore;
	COLOR = vec4(up / 100.0, forest, field, 0.5 + 0.5 * (c.b - c.g));
}
