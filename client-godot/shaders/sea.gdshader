shader_type canvas_item;
#include "noise.gdshaderinc"
uniform sampler2D near_land : filter_linear, repeat_disable;
uniform sampler2D coast : filter_linear, repeat_disable; // 0 at sea, 1 on land, blurred
uniform vec2 extent;
uniform float moving = 1.0;
varying vec2 place;

void vertex() {
	place = VERTEX;
}

void fragment() {
	float px = fwidth(place.x);
	vec2 edge = min(place, extent - place);
	float inside = smoothstep(0.0, 260.0, min(edge.x, edge.y) / 4.0); // the globe joins the left and right edges
	vec2 q = place / 4.0 + 4000.0;
	vec2 n = place + 8000.0;
	float near = texture(near_land, place / extent + 0.006 * (vec2(fbm(q * 0.012), fbm(q * 0.012 + 40.0)) - 0.48)).r * inside;
	float wave = mix(0.5, fbm(q * vec2(0.012, 0.03)), inside);
	float shore = texture(coast, place / extent).r * inside;
	vec3 deep = vec3(0.030, 0.105, 0.190);
	vec3 shelf = vec3(0.060, 0.245, 0.345);
	vec3 shallow = vec3(0.15, 0.47, 0.50);
	vec3 color = mix(deep, shelf, smoothstep(0.02, 0.8, near)) * (0.88 + 0.24 * wave);
	color = mix(color, shallow, smoothstep(0.03, 0.5, shore) * 0.85);
	float reef = smoothstep(0.50, 0.70, fbm(q * 0.06 + 12.0)) * smoothstep(0.55, 0.85, near) * (1.0 - smoothstep(0.02, 0.2, shore));
	color = mix(color, mix(vec3(0.13, 0.42, 0.44), vec3(0.22, 0.47, 0.42), noise(n * 0.06)), reef * 0.65);
	float close = 1.0 - smoothstep(0.25, 1.1, px);
	float t = TIME * moving;
	if (close > 0.0 && inside > 0.0) {
		float ripple = noise(n * vec2(0.10, 0.27) + vec2(t * 0.25, t * 0.12)) * noise(n * vec2(0.23, 0.55) - vec2(t * 0.2, 0.0));
		color += close * 0.16 * (ripple - 0.25) * vec3(0.7, 1.0, 1.05);
	}
	float line = shore + 0.05 * (noise(n * 0.09) - 0.5) + 0.025 * sin(t * 0.8 + 5.0 * noise(n * 0.01));
	float foam = smoothstep(0.37, 0.45, line) + 0.45 * smoothstep(0.025, 0.0, abs(line - 0.29));
	color = mix(color, vec3(0.83, 0.92, 0.92), foam * 0.7 * smoothstep(0.35, 0.75, noise(n * 0.4) + 0.35 * noise(n * 0.07)) * (1.0 - smoothstep(0.8, 3.0, px)));
	COLOR = vec4(color, 1.0);
}
