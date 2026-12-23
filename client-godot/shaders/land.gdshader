shader_type canvas_item;
// Colours and lights the relief. The closer the view, the finer the detail.
#include "noise.gdshaderinc"
uniform sampler2D relief : filter_linear_mipmap, repeat_disable;
uniform sampler2D coast : filter_linear, repeat_disable; // 0 at sea, 1 on land, blurred
uniform vec2 extent;
varying vec2 place;

void vertex() {
	place = VERTEX;
}

float up(vec2 q, float lod) {
	return textureLod(relief, q / extent, lod).r * 100.0;
}

float small(vec2 q) {
	return noise(q * 0.45) * 1.3 + noise(q * 1.1 + 5.0) * 0.6 + noise(q * 2.7 + 11.0) * 0.26;
}

void fragment() {
	float px = fwidth(place.x); // map units in one screen pixel
	float lod = max(0.0, log2(px * float(textureSize(relief, 0).x) / extent.x));
	vec4 t = textureLod(relief, place / extent, lod);
	float high = t.r * 100.0;
	float forest = t.g;
	float dry = clamp(1.0 - 2.0 * t.a, 0.0, 1.0);
	float cold = clamp(2.0 * t.a - 1.0, 0.0, 1.0);
	float near = 1.0 - smoothstep(0.12, 0.5, px);
	vec2 q = place + 4000.0;

	float e = max(1.5, px);
	vec2 slope = vec2(up(place + vec2(e, 0), lod) - up(place - vec2(e, 0), lod), up(place + vec2(0, e), lod) - up(place - vec2(0, e), lod)) / (2.0 * e);
	float steep = length(slope);
	if (near > 0.0) {
		float d = 0.35;
		float here = small(q);
		slope += near * vec2(small(q + vec2(d, 0)) - here, small(q + vec2(0, d)) - here) / d * (0.10 + 0.45 * smoothstep(0.3, 1.1, steep));
	}
	vec3 normal = normalize(vec3(-slope * 0.62, 1.0));
	vec3 sun = normalize(vec3(-0.62, -0.58, 0.72));
	float light = dot(normal, sun) / sun.z;

	float shade = 0.0; // of higher ground between here and the sun
	for (int n = 1; n <= 9; n++) {
		float far = float(n * n) * 0.75 + 2.0;
		shade = max(shade, (up(place + sun.xy * far, max(lod, float(n) * 0.25)) - high - far * 0.72) / (4.0 + far * 0.2));
	}
	light = mix(0.40, 1.0, clamp(light, 0.0, 1.0)) + 0.55 * max(0.0, light - 1.0); // the sky lights the shadows too
	light *= 1.0 - 0.38 * clamp(shade, 0.0, 1.0);

	float broad = fbm(q * 0.008);
	float patchy = fbm(q * 0.05);
	float fine = noise(q * 0.5) * 0.5 + noise(q * 1.7) * 0.5;
	vec3 grass = mix(vec3(0.27, 0.38, 0.15), vec3(0.45, 0.50, 0.23), smoothstep(0.3, 0.65, broad));
	grass = mix(grass, vec3(0.55, 0.51, 0.29), 0.55 * smoothstep(0.5, 0.75, patchy));
	grass *= 0.86 + 0.28 * mix(0.5, fine, clamp(1.4 - px, 0.3, 1.0));

	// Fields: long plots in a turned grid, each with its own crop
	if (t.b > 0.02) {
		float turn = floor(noise(floor(q / 260.0)) * 6.0) * 0.5;
		vec2 r = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * q;
		r += 3.0 * vec2(noise(q * 0.03), noise(q * 0.03 + 20.0));
		float row = floor(r.y / 17.0);
		float along = r.x / 27.0 + hash(vec2(row, 3.0)) * 5.0;
		vec2 cell = vec2(floor(along), row);
		float crop = hash(cell + 100.0);
		vec3 c = crop < 0.25 ? vec3(0.66, 0.56, 0.27) : crop < 0.45 ? vec3(0.45, 0.53, 0.20) : crop < 0.65 ? vec3(0.33, 0.44, 0.17) : crop < 0.82 ? vec3(0.55, 0.55, 0.27) : vec3(0.44, 0.33, 0.21);
		c *= 1.0 + 0.16 * sin((crop > 0.5 ? r.x : r.y) * 3.4) * (1.0 - smoothstep(0.25, 0.8, px));
		vec2 rim = min(vec2(fract(along) * 27.0, fract(r.y / 17.0) * 17.0), vec2((1.0 - fract(along)) * 27.0, (1.0 - fract(r.y / 17.0)) * 17.0));
		c = mix(vec3(0.20, 0.29, 0.12), c, smoothstep(0.4, 0.9 + px, min(rim.x, rim.y)));
		grass = mix(grass, c * (0.92 + 0.16 * fine), smoothstep(0.35, 0.65, t.b) * step(0.18, hash(cell + 40.0)));
	}
	vec3 color = grass;
	vec3 sand = mix(vec3(0.80, 0.66, 0.43), vec3(0.66, 0.49, 0.31), smoothstep(0.35, 0.7, patchy));
	float dune = sin(dot(q, vec2(0.16, 0.42)) + 9.0 * fbm(q * 0.02));
	sand *= 1.0 + 0.07 * dune;
	color = mix(color, sand, smoothstep(0.32, 0.62, dry + 0.35 * (patchy - 0.45)));
	vec3 floor_ = mix(vec3(0.10, 0.19, 0.085), vec3(0.18, 0.28, 0.12), noise(q * 0.22));
	color = mix(color, floor_, forest * (1.0 - 0.5 * near));
	color = mix(color, vec3(0.41, 0.38, 0.23) * (0.8 + 0.4 * patchy), smoothstep(8.0, 20.0, high) * (1.0 - forest) * 0.75);
	vec3 rock = mix(vec3(0.33, 0.30, 0.27), vec3(0.50, 0.46, 0.41), fbm(q * 0.09 + vec2(0.0, high * 0.12)));
	rock *= 0.88 + 0.24 * fine;
	rock = mix(rock, rock * vec3(1.2, 0.96, 0.74), dry);
	color = mix(color, rock, clamp(smoothstep(0.35, 0.85, steep) + smoothstep(30.0, 46.0, high), 0.0, 1.0) * (1.0 - 0.7 * forest));
	float white = smoothstep(47.0, 55.0, high + 9.0 * (patchy - 0.5) - 4.0 * steep) * (1.0 - 0.8 * dry);
	white = max(white, smoothstep(0.35, 0.6, cold + 0.35 * (patchy - 0.45)) * (1.0 - 0.45 * smoothstep(0.7, 1.4, steep)) * (1.0 - 0.45 * forest));
	color = mix(color, vec3(0.80, 0.84, 0.89), white);
	if (near > 0.0) { // blades and grains
		float grain = noise(q * vec2(9.0, 4.0)) * noise(q * vec2(3.1, 2.3) + 8.0);
		color *= 1.0 + near * (grain - 0.25) * 0.5 * (1.0 - white * 0.7);
	}
	float c = texture(coast, place / extent).r + 0.10 * (noise(q * 0.12) - 0.5);
	float beach = (1.0 - smoothstep(0.60, 0.74, c)) * (1.0 - smoothstep(5.0, 12.0, high)) * (1.0 - cold);
	color = mix(color, vec3(0.80, 0.71, 0.51) * (0.9 + 0.2 * fine), beach * 0.9);
	color *= mix(1.0, 0.72, (1.0 - smoothstep(0.40, 0.56, c)) * beach); // wet sand
	COLOR = vec4(color * light * mix(vec3(0.90, 0.98, 1.16), vec3(1.0), smoothstep(0.35, 0.95, light)), 1.0);
}
