shader_type canvas_item;
render_mode blend_premul_alpha;
uniform sampler2D atlas : filter_linear_mipmap, repeat_disable;
uniform float moving = 1.0;
uniform float shown = 1.0;
varying flat vec4 info; // picture, brightness, moment, how much it bends

void vertex() {
	info = INSTANCE_CUSTOM;
	float high = max(0.0, 0.88 - UV.y);
	VERTEX.x += high * high * info.w * 0.10 * sin(TIME * 1.3 * moving + info.z * 6.28);
}

void fragment() {
	vec2 cell = vec2(mod(info.x, 8.0), floor(info.x / 8.0));
	vec4 c = texture(atlas, (cell + clamp(UV, 0.01, 0.99)) / vec2(8.0, 2.0));
	COLOR = vec4(c.rgb * info.y, c.a) * shown;
}
