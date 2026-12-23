shader_type canvas_item;
// Wraps the flat map around a ball. The rect is 2.5 radii wide to leave room for the glow.
uniform sampler2D surface : filter_linear_mipmap, repeat_enable;
uniform float turn = 0.0;
const float TILT = 0.35;

void fragment() {
	vec2 q = (UV - 0.5) * 2.5;
	float r = length(q);
	vec3 sun = normalize(vec3(-0.45, -0.5, 0.75));
	vec3 glow = vec3(0.25, 0.62, 1.0);
	float lit = 0.45 + 0.55 * clamp(dot(normalize(vec3(q, 0.35)), sun) + 0.4, 0.0, 1.0);
	float halo = exp(-(max(r, 1.0) - 1.0) * 14.0) * 0.75 * smoothstep(1.25, 1.12, r) * lit;
	vec4 outside = vec4(glow, halo);
	vec2 e = q / max(r, 0.0001) * min(r, 0.9995);
	vec3 n = vec3(e, sqrt(1.0 - dot(e, e)));
	vec3 t = vec3(n.x, n.y * cos(TILT) - n.z * sin(TILT), n.y * sin(TILT) + n.z * cos(TILT));
	vec2 at = vec2(atan(t.x, t.z) / TAU + turn, clamp(asin(clamp(t.y, -1.0, 1.0)) / PI * 1.3 + 0.5, 0.004, 0.996));
	float level = log2(max(1.0, float(textureSize(surface, 0).x) * fwidth(e.x) / TAU / max(n.z, 0.12)));
	vec3 c = textureLod(surface, at, level).rgb * 1.12;
	float day = clamp(dot(n, sun) * 1.15 + 0.12, 0.05, 1.0);
	c = c * day + glow * pow(1.0 - n.z, 3.0) * 0.7 * day;
	COLOR = mix(vec4(c, 1.0), outside, smoothstep(0.996, 1.004, r));
}
