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
