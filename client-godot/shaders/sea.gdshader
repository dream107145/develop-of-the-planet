shader_type canvas_item;
#include "noise.gdshaderinc"
uniform sampler2D near_land : filter_linear, repeat_disable;
uniform vec2 extent;
varying vec2 place;

void vertex() {
	place = VERTEX;
}

void fragment() {
	vec2 edge = min(place, extent - place);
	float inside = smoothstep(0.0, 260.0, min(edge.x, edge.y)); // the globe joins the left and right edges
	float near = texture(near_land, place / extent).r * inside;
	float wave = mix(0.5, fbm(place * vec2(0.012, 0.03)), inside);
	vec3 deep = vec3(0.035, 0.115, 0.205);
	vec3 shelf = vec3(0.085, 0.31, 0.42);
	COLOR = vec4(mix(deep, shelf, smoothstep(0.02, 0.75, near)) * (0.88 + 0.24 * wave), 1.0);
}
