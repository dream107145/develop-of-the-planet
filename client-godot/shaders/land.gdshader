shader_type canvas_item;
// Colours and lights the relief. The closer the view, the finer the detail.
#include "noise.gdshaderinc"
const float S = 4.0; // large shapes are described in quarter units
uniform sampler2D relief : filter_linear_mipmap, repeat_disable; // the whole planet
uniform sampler2D close_up : filter_linear, repeat_disable; // the part in view, much finer
uniform vec2 close_from;
uniform vec2 close_span = vec2(0.0);
uniform sampler2D coast : filter_linear, repeat_disable; // 0 at sea, 1 on land, blurred
uniform sampler2D climate : filter_linear, repeat_disable; // swamp, warmth, savanna
uniform sampler2D banks : filter_linear, repeat_disable; // how close a river or lake is
uniform vec2 extent;
uniform vec4 volcanoes[8];
uniform float moving = 1.0;
const float LEVEL = 22.0; // as in relief.gd
const float TALL = 2.0;
varying vec2 spot;

void vertex() {
	spot = VERTEX;
}

vec4 at(vec2 here, float lod) {
	vec2 c = (here - close_from) / max(close_span, vec2(1.0));
	if (close_span.x > 0.0 && c.x > 0.002 && c.y > 0.002 && c.x < 0.998 && c.y < 0.998) {
		return textureLod(close_up, c, 0.0);
	}
	return textureLod(relief, here / extent, lod);
}

float up(vec2 here, float lod) {
	return at(here, lod).r * 100.0 * S;
}

float lift(vec2 here, float lod) {
	return max(0.0, at(here, lod).r * 100.0 - LEVEL) * TALL;
}

// The land is seen from an angle, as the buildings are, so high ground rises on the screen and covers what lies behind.
vec2 seen(vec2 here, float lod) {
	float most = max(at(here + vec2(0.0, 60.0), max(lod, 4.5)).r, max(at(here, max(lod, 4.5)).r, at(here + vec2(0.0, 120.0), max(lod, 4.5)).r)) * 100.0;
	float top = min(150.0, (most * 2.0 + 8.0 - LEVEL) * TALL); // no ground around here rises further
	if (top <= 0.0) {
		return here;
	}
	float before = top;
	for (int k = 1; k <= 25; k++) {
		float far = top - float(k) * 6.0;
		if (far < 0.0) {
			break;
		}
		if (lift(here + vec2(0.0, far), lod) >= far) {
			float low = far;
			float high = before;
			for (int n = 0; n < 5; n++) {
				float middle = (low + high) * 0.5;
				if (lift(here + vec2(0.0, middle), lod) >= middle) {
					low = middle;
				} else {
					high = middle;
				}
			}
			return here + vec2(0.0, (low + high) * 0.5);
		}
		before = far;
	}
	return here;
}

float small(vec2 q) {
	return noise(q * 0.45) * 1.3 + noise(q * 1.1 + 5.0) * 0.6 + noise(q * 2.7 + 11.0) * 0.26;
}

float crowns(vec2 q) { // tree tops from above
	vec2 i = floor(q);
	float best = 1.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 c = i + vec2(float(x), float(y));
			vec2 d = c + 0.2 + 0.6 * vec2(hash(c), hash(c + 71.0)) - q;
			best = min(best, dot(d, d));
		}
	}
	return 1.0 - best;
}

// Which farming region this is (xy) and how far its border is (z). Fields point the same way inside a region.
vec3 region(vec2 q) {
	q = (q + 14.0 * vec2(noise(q * 0.03), noise(q * 0.03 + 50.0)) + 2.0 * vec2(noise(q * 0.2), noise(q * 0.2 + 50.0))) / 110.0;
	vec2 i = floor(q);
	vec2 mine = i, middle = i, middle2 = i;
	float first = 99.0, second = 99.0;
	for (int y = -1; y <= 1; y++) {
		for (int x = -1; x <= 1; x++) {
			vec2 c = i + vec2(float(x), float(y));
			vec2 m = c + 0.15 + 0.7 * vec2(hash(c + 300.0), hash(c + 371.0));
			float d = dot(m - q, m - q);
			if (d < first) {
				second = first;
				middle2 = middle;
				first = d;
				middle = m;
				mine = c;
			} else if (d < second) {
				second = d;
				middle2 = m;
			}
		}
	}
	return vec3(mine, (second - first) / (2.0 * max(0.05, distance(middle, middle2))) * 110.0 * S);
}

void fragment() {
	float px = fwidth(spot.x); // map units in one screen pixel
	float lod = max(0.0, log2(px * float(textureSize(relief, 0).x) / extent.x));
	vec2 place = seen(spot, lod);
	vec4 t = at(place, lod);
	float high = t.r * 100.0;
	float forest = t.g;
	float dry = clamp(1.0 - 2.0 * t.a, 0.0, 1.0);
	float cold = clamp(2.0 * t.a - 1.0, 0.0, 1.0);
	float near = 1.0 - smoothstep(0.12, 0.5, px);
	vec3 air = texture(climate, place / extent).rgb;
	float wet = texture(banks, place / extent).r;
	vec2 q = place / S + 4000.0; // large shapes
	vec2 n = place + 8000.0; // small ones

	bool finer = close_span.x > 0.0;
	float e = max(finer ? close_span.x / float(textureSize(close_up, 0).x) : 5.9, max(px, 2.0)); // finer steps would show the limits of the numbers
	vec2 slope = vec2(up(place + vec2(e, 0), lod) - up(place - vec2(e, 0), lod), up(place + vec2(0, e), lod) - up(place - vec2(0, e), lod)) / (2.0 * e);
	float steep = length(slope);
	if (near > 0.0) {
		float d = 0.35;
		float here = small(n);
		slope += near * vec2(small(n + vec2(d, 0)) - here, small(n + vec2(0, d)) - here) / d * (0.10 + 0.45 * smoothstep(0.3, 1.1, steep));
	}
	float leaves = forest * (1.0 - smoothstep(4.0, 11.0, px)) * smoothstep(0.35, 1.3, px);
	float crown = 0.5;
	if (leaves > 0.01) {
		vec2 w = n * 0.095;
		crown = crowns(w);
		slope += leaves * 1.5 * vec2(crowns(w + vec2(0.12, 0)) - crown, crowns(w + vec2(0, 0.12)) - crown) / 0.12 * 0.5;
	}
	vec3 normal = normalize(vec3(-slope * 0.62, 1.0));
	vec3 sun = normalize(vec3(-0.62, -0.58, 0.72));
	float light = dot(normal, sun) / sun.z;

	float shade = 0.0; // of higher ground between here and the sun
	for (int k = 1; k <= 11; k++) {
		float far = (float(k * k) * 0.55 + 0.6) * S;
		shade = max(shade, (up(place + sun.xy * far, max(lod, float(k) * 0.25)) - high * S - far * 0.72) / (4.0 * S + far * 0.2));
	}
	light = mix(0.40, 1.0, clamp(light, 0.0, 1.0)) + 0.55 * max(0.0, light - 1.0); // the sky lights the shadows too
	light *= 1.0 - 0.38 * clamp(shade, 0.0, 1.0);

	float broad = fbm(q * 0.008);
	float patchy = fbm(q * 0.05);
	float spots = fbm(n * 0.035);
	float fine = noise(n * 0.5) * 0.5 + noise(n * 1.7) * 0.5;
	fine = mix(0.5, fine, clamp(1.4 - px, 0.0, 1.0));

	// Grass, from lush to golden savanna, brown tundra and dark swamp
	vec3 grass = mix(vec3(0.27, 0.38, 0.15), vec3(0.45, 0.50, 0.23), smoothstep(0.3, 0.65, broad));
	grass = mix(grass, vec3(0.55, 0.51, 0.29), 0.45 * smoothstep(0.5, 0.75, patchy));
	grass = mix(grass, vec3(0.31, 0.43, 0.16), 0.6 * smoothstep(0.45, 0.65, spots));
	vec3 gold = mix(vec3(0.62, 0.53, 0.27), vec3(0.50, 0.47, 0.22), smoothstep(0.35, 0.65, spots));
	grass = mix(grass, gold, air.b * 0.85 * (1.0 - smoothstep(0.1, 0.5, wet)));
	float polar = 1.0 - smoothstep(0.12, 0.30, air.g + 0.12 * (patchy - 0.5));
	vec3 tundra = mix(vec3(0.42, 0.37, 0.24), vec3(0.44, 0.27, 0.19), smoothstep(0.45, 0.65, spots));
	tundra = mix(tundra, vec3(0.55, 0.57, 0.50), smoothstep(0.58, 0.72, patchy));
	grass = mix(grass, tundra, polar * 0.85);
	vec3 marsh = mix(vec3(0.20, 0.27, 0.13), vec3(0.33, 0.36, 0.17), smoothstep(0.4, 0.6, spots));
	float pool = smoothstep(0.545, 0.565, fbm(n * 0.017 + 40.0)) * smoothstep(0.35, 0.7, air.r) * (1.0 - smoothstep(4.0, 8.0, high)) * (1.0 - smoothstep(0.1, 0.5, t.b));
	marsh = mix(marsh, vec3(0.15, 0.17, 0.08), smoothstep(0.52, 0.545, fbm(n * 0.017 + 40.0)));
	grass = mix(grass, marsh, air.r);
	grass *= 0.86 + 0.28 * fine;

	// Fields: long plots in a turned grid, each with its own crop
	if (t.b > 0.02) {
		vec3 farms = region(q);
		float turn = 0.785 + (hash(farms.xy + 500.0) - 0.5) * 0.5; // nearly along the streets of the towns
		vec2 r = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * (n / vec2(1.0, 0.56));
		r += 9.0 * vec2(noise(n * 0.012), noise(n * 0.012 + 20.0));
		vec2 wide = vec2(64.0, 38.0);
		float row = floor(r.y / wide.y);
		float along = r.x / wide.x + hash(vec2(row, 3.0) + 900.0) * 5.0;
		vec2 cell = vec2(floor(along), row) + 2000.0 + floor(hash(farms.xy + 600.0) * 300.0);
		float crop = hash(cell + 100.0);
		vec3 c = crop < 0.22 ? vec3(0.68, 0.57, 0.27) : crop < 0.42 ? vec3(0.45, 0.53, 0.20) : crop < 0.62 ? vec3(0.32, 0.43, 0.17) : crop < 0.76 ? vec3(0.57, 0.56, 0.28) : crop < 0.82 ? vec3(0.66, 0.60, 0.16) : crop < 0.86 ? vec3(0.46, 0.38, 0.50) : vec3(0.44, 0.33, 0.21);
		float rows_ = sin((crop > 0.5 ? r.x : r.y) * 1.9);
		c *= 1.0 + (0.10 + 0.14 * near) * rows_ * (1.0 - smoothstep(0.5, 1.6, px));
		vec2 rim = min(vec2(fract(along), fract(r.y / wide.y)) * wide, vec2(1.0 - fract(along), 1.0 - fract(r.y / wide.y)) * wide);
		float edge = min(rim.x, rim.y);
		float path = step(0.78, hash(vec2(row, 5.0) + 700.0)) * (1.0 - smoothstep(1.6, 2.2, rim.y));
		c = mix(vec3(0.17, 0.26, 0.11), c, smoothstep(0.8, 1.6 + px, edge + 1.2 * noise(n * 0.4)));
		c = mix(vec3(0.17, 0.26, 0.11), c, smoothstep(3.6, 4.6 + px, farms.z + 1.2 * noise(n * 0.4)));
		c = mix(c, vec3(0.60, 0.51, 0.36), max(path, 1.0 - smoothstep(1.7, 2.4 + px, farms.z)));
		grass = mix(grass, c * (0.90 + 0.20 * fine), smoothstep(0.35, 0.65, t.b) * step(0.16, hash(cell + 40.0)));
	}
	vec3 color = grass;

	// Desert: dunes, stony plains and red table mountains
	vec3 sand = mix(vec3(0.80, 0.66, 0.43), vec3(0.66, 0.49, 0.31), smoothstep(0.35, 0.7, patchy));
	float dune = sin(dot(q, vec2(0.16, 0.42)) + 9.0 * fbm(q * 0.02)) + 0.6 * sin(dot(n, vec2(0.10, 0.31)) + 8.0 * noise(n * 0.02)) * (1.0 - smoothstep(1.5, 5.0, px));
	sand *= 1.0 + 0.07 * dune;
	vec3 strata = mix(vec3(0.62, 0.34, 0.20), vec3(0.78, 0.52, 0.33), 0.5 + 0.5 * sin(high * 3.1 + 2.0 * noise(q * 0.2)));
	sand = mix(sand, strata, smoothstep(5.0, 8.0, high) * 0.9);
	float green = smoothstep(0.12, 0.42, wet + 0.2 * (spots - 0.5));
	color = mix(color, sand, smoothstep(0.32, 0.62, dry + 0.35 * (patchy - 0.45)) * (1.0 - 0.9 * green));

	vec3 ground = mix(vec3(0.10, 0.19, 0.085), vec3(0.18, 0.28, 0.12), noise(n * 0.1));
	ground = mix(ground, mix(vec3(0.055, 0.17, 0.07), vec3(0.13, 0.27, 0.08), noise(n * 0.07)), smoothstep(0.62, 0.8, air.g)); // jungle
	ground = mix(ground, mix(vec3(0.09, 0.17, 0.12), vec3(0.20, 0.24, 0.13), noise(n * 0.08)), 1.0 - smoothstep(0.2, 0.42, air.g)); // taiga
	ground *= mix(1.0, 0.55 + 0.75 * crown, leaves);
	color = mix(color, ground, forest * (1.0 - 0.5 * near));
	color = mix(color, vec3(0.41, 0.38, 0.23) * (0.8 + 0.4 * patchy), smoothstep(8.0, 20.0, high) * (1.0 - forest) * 0.75 * (1.0 - dry));
	vec3 rock = mix(vec3(0.33, 0.30, 0.27), vec3(0.50, 0.46, 0.41), fbm(q * 0.09 + vec2(0.0, high * 0.12)));
	rock *= 0.80 + 0.22 * fine + 0.22 * spots;
	rock = mix(rock, rock * vec3(1.35, 0.92, 0.66), dry);
	color = mix(color, rock, clamp(smoothstep(0.38, 0.9, steep) + smoothstep(30.0, 46.0, high), 0.0, 1.0) * (1.0 - 0.7 * forest) * (1.0 - 0.5 * dry));
	float white = smoothstep(47.0, 55.0, high + 9.0 * (patchy - 0.5) + 5.0 * (spots - 0.5) - 4.0 * steep) * (1.0 - 0.8 * dry);
	white = max(white, smoothstep(0.35, 0.6, cold + 0.35 * (patchy - 0.45)) * (1.0 - 0.45 * smoothstep(0.7, 1.4, steep)) * (1.0 - 0.45 * forest));
	vec3 snow = vec3(0.80, 0.84, 0.89);
	float crack = 1.0 - smoothstep(0.0, 0.035 + 0.01 * px, abs(noise(mat2(vec2(0.026, 0.011), vec2(-0.006, 0.014)) * n + 3.0 * fbm(n * 0.012)) - 0.5)); // glaciers
	snow = mix(snow, vec3(0.42, 0.63, 0.76), crack * polar * 0.75 * (1.0 - smoothstep(2.0, 6.0, px)));
	color = mix(color, snow, white);

	// Volcanoes: dark ash, old lava and a glowing crater
	float glow = 0.0;
	for (int k = 0; k < 8; k++) {
		if (volcanoes[k].z > 0.0) {
			vec2 to = place / S - volcanoes[k].xy;
			float d = length(to) / volcanoes[k].z;
			if (d < 1.0) {
				vec3 ash = mix(vec3(0.17, 0.15, 0.15), vec3(0.30, 0.24, 0.22), spots) * (0.85 + 0.3 * fine);
				color = mix(color, ash, smoothstep(0.92, 0.55, d + 0.25 * (patchy - 0.5)));
				float stream = 1.0 - smoothstep(0.0, 0.07, abs(noise(vec2(atan(to.y, to.x) * 2.2 + 90.0, d * 2.0)) - 0.5));
				glow = max(smoothstep(0.075, 0.05, d + 0.02 * noise(n * 0.1)), stream * smoothstep(0.46, 0.12, d) * smoothstep(0.45, 0.62, noise(n * 0.05)));
			}
		}
	}

	if (near > 0.0) { // blades and grains
		float grain = noise(n * vec2(9.0, 4.0)) * noise(n * vec2(3.1, 2.3) + 8.0);
		color *= 1.0 + near * (grain - 0.25) * 0.5 * (1.0 - white * 0.7);
	}
	float c = texture(coast, place / extent).r + 0.10 * (noise(n * 0.05) - 0.5);
	float beach = (1.0 - smoothstep(0.62, 0.78, c)) * (1.0 - smoothstep(5.0, 12.0, high)) * (1.0 - cold);
	color = mix(color, vec3(0.80, 0.71, 0.51) * (0.9 + 0.2 * fine), beach * 0.9);
	color *= mix(1.0, 0.72, (1.0 - smoothstep(0.42, 0.58, c)) * beach); // wet sand
	pool *= (1.0 - beach) * (1.0 - forest * 0.6);
	vec3 still_ = vec3(0.10, 0.20, 0.19) + 0.10 * noise(n * vec2(0.1, 0.3) + TIME * 0.15 * moving);
	color = color * light * mix(vec3(0.90, 0.98, 1.16), vec3(1.0), smoothstep(0.35, 0.95, light));
	color = mix(color, still_, pool);
	float beat = 0.85 + 0.15 * sin(TIME * 1.4 * moving + n.x * 0.02);
	COLOR = vec4(mix(color, mix(vec3(0.95, 0.28, 0.05), vec3(1.0, 0.75, 0.25), fine) * beat, clamp(glow, 0.0, 1.0)), 1.0);
}
