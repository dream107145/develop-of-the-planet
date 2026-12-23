float hash(vec2 q) {
	// Whole numbers only: with fractions, rounding differs between neighbours and leaves small dashes.
	uvec2 u = uvec2(ivec2(q));
	uvec2 v = 1103515245u * ((u >> 1u) ^ u.yx);
	uint n = 1103515245u * (v.x ^ (v.y >> 3u));
	return float(n >> 8u) / 16777215.0;
}

float noise(vec2 q) {
	vec2 i = floor(q);
	vec2 f = fract(q);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}

float fbm(vec2 q) {
	float sum = 0.0;
	float part = 0.5;
	for (int n = 0; n < 5; n++) {
		sum += part * noise(q);
		q = q * 2.03 + 17.0;
		part *= 0.5;
	}
	return sum;
}
