shader_type canvas_item;
// The climate of the planet: swamp, warmth (0 at the poles, 1 at the equator) and savanna.
render_mode unshaded, blend_disabled;
#include "noise.gdshaderinc"
#include "cells.gdshaderinc"
uniform sampler2D cells : filter_linear, repeat_disable; // forest, desert, snow, elevation
uniform vec2 extent;

void fragment() {
	vec2 q = UV * extent / 4.0 + 4000.0;
	vec4 c = soft(cells, UV);
	float warm = clamp(1.06 - 1.12 * abs(UV.y * 2.0 - 1.0) + 0.5 * (fbm(q * 0.005) - 0.48), 0.0, 1.0);
	float moist = fbm(q * 0.0085 + 90.0) + 0.10 * (noise(q * 0.06) - 0.5);
	float open = clamp(1.0 - c.g * 2.2 - c.b * 2.0, 0.0, 1.0) * (1.0 - smoothstep(0.36, 0.44, c.a));
	float swamp = smoothstep(0.545, 0.60, moist) * open;
	float savanna = clamp(smoothstep(0.62, 0.78, warm) * (1.0 - smoothstep(0.42, 0.52, moist)) + 0.9 * smoothstep(0.08, 0.35, c.g), 0.0, 1.0) * (1.0 - c.r);
	COLOR = vec4(swamp, warm, savanna, 1.0);
}
