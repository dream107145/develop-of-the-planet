shader_type canvas_item;
#include "noise.gdshaderinc"
uniform vec2 size = vec2(1600.0, 900.0);

void fragment() {
	vec2 p = UV * size;
	float cloud = fbm(p * 0.0035 + 3.0) * fbm(p * 0.006 + 40.0);
	vec3 c = mix(vec3(0.012, 0.030, 0.060), vec3(0.05, 0.13, 0.24), smoothstep(0.12, 0.5, cloud));
	vec2 cell = floor(p / 26.0);
	vec2 star = (cell + 0.15 + 0.7 * vec2(hash(cell), hash(cell + 9.0))) * 26.0;
	float bright = pow(hash(cell + 21.0), 9.0);
	c += vec3(0.85, 0.93, 1.0) * bright * smoothstep(1.7, 0.2, length(p - star));
	COLOR = vec4(c, 1.0);
}
