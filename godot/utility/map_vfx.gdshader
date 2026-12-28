shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, blend_mix;
// Draws the PS3 SQB particle nodes which map_particles.gdshader moves. INSTANCE_CUSTOM holds
// the age, the life and the random identity of a particle. Its transform holds the position
// and the axes of its emitter. A mesh which never moves is drawn without particles (still).
// Times are source ticks (30 per second), lengths are metres.

#ifdef DISTORT
// The atlas holds offsets, not colours.
uniform sampler2D atlas : repeat_enable, filter_linear_mipmap;
uniform sampler2D screen : hint_screen_texture, repeat_disable, filter_linear;
varying float strength;
#else
uniform sampler2D atlas : source_color, repeat_enable, filter_linear_mipmap;
#endif
// Second texture of a mesh: blended colours, or offsets for the first one.
uniform sampler2D atlas2 : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D warp : repeat_enable, filter_linear_mipmap;
uniform int uv_mode; // 0 one texture, 1 blend of two, 2 separate alpha blend, 3 offset
varying vec2 second_uv;
varying float second_amount;
varying float second_alpha;
#ifdef GLOSS
// Highlight of the console, indexed by the angle between the surface and a light.
uniform sampler2D highlight_ramp : source_color, repeat_disable, filter_linear;
uniform sampler2D normal_map : hint_normal, repeat_enable, filter_linear_mipmap;
uniform bool has_highlight;
uniform bool has_normal;
varying vec2 normal_uv;
varying float normal_warp;
// Exponent of the normal mapped highlight. The console constant was not read.
uniform float gloss_power = 24.0;
varying vec3 particle_color;
varying vec3 matter;
#endif
#ifdef SOFT
// The console fades these layers where they meet the scene.
uniform sampler2D depth_texture : hint_depth_texture, repeat_disable, filter_nearest;
uniform float soft_distance;
#endif
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform int seed;
uniform int row;
uniform int duration;
uniform int lifetime; // duration plus the random extra lifetime
uniform bool still; // single looping mesh, played from the scene time
uniform int billboard; // 0 world, 1 camera, 3 vertical axis
uniform bool streak; // follow the velocity, stored in the first axis of the transform
uniform int axes; // rotation mask: 1 X, 2 Y, 4 Z
uniform vec3 scale_random; // added to the scale tracks, drawn at birth
uniform vec3 rotation_random; // added to the rotation tracks, drawn at birth
uniform ivec3 scale_pick = ivec3(0, 1, 2); // random scale value used by each axis
uniform int flip; // rotation axes that may be negated: 1 X, 2 Y, 4 Z
uniform int uv_flip; // texture axes that may be mirrored: 1 U, 2 V
uniform bool scale_first; // scale the corners before rotating them
uniform vec4 region;
uniform vec4 alternate;
uniform int frames;
uniform bool is_mesh;
uniform bool morph;
// Type 4 nodes are small point sprites.
uniform bool points;
// World size of the meshes which the console code stretches (node byte 268).
uniform bool stretchable;
instance uniform vec3 stretch = vec3(1.0);
uniform vec2 loop_range;
uniform vec3 pivot; // node origin, for meshes authored away from their emitter
// Largest point of the console, as a fraction of the height of its 720 line screen.
const float POINT_LIMIT = 20.0 / 720.0;
// The converter enables this in the additive variant.
const bool ADDITIVE = false;
// Balance of bright warm additive light, fitted on a capture of the console torch.
// Without it the overlapping flame sprites saturate red and green into yellow.
uniform vec3 fire_balance = vec3(1.8, 0.38, 0.4);
// The console blends alpha in sRGB. Linear blending lets far more of the level show
// through dark matter (smoke, tar), so its alpha is raised by this exponent.
const float DARK_GAMMA = 2.0;
varying vec4 tint;

float random(uint n) {
	n = (n ^ 61u) ^ (n >> 16u);
	n *= 9u;
	n ^= n >> 4u;
	n *= 668265261u;
	n ^= n >> 15u;
	return float(n & 16777215u) / 16777216.0;
}

mat2 rotate_plane(float angle) {
	return mat2(vec2(cos(angle), sin(angle)), vec2(-sin(angle), cos(angle)));
}

vec3 rotate_local(vec3 point, vec3 angle) {
	if ((axes & 1) != 0) {
		point.yz = rotate_plane(angle.x) * point.yz;
	}
	if ((axes & 2) != 0) {
		point.zx = rotate_plane(angle.y) * point.zx;
	}
	if ((axes & 4) != 0) {
		point.xy = rotate_plane(angle.z) * point.xy;
	}
	return point;
}

vec4 sample_track(int texel, float age) {
	int tick = int(age);
	ivec2 key = ivec2(tick, 6 * row + texel);
	ivec2 next = ivec2(min(tick + 1, duration), key.y);
	return mix(texelFetch(tracks, key, 0), texelFetch(tracks, next, 0), fract(age));
}

vec3 to_linear(vec3 color) {
	return mix(pow((color + 0.055) / 1.055, vec3(2.4)), color / 12.92, lessThan(color, vec3(0.04045)));
}

vec3 to_srgb(vec3 color) {
	return mix(pow(color, vec3(1.0 / 2.4)) * 1.055 - 0.055, color * 12.92, lessThan(color, vec3(0.0031308)));
}

void vertex() {
	mat3 emitter_basis = mat3(MODEL_MATRIX);
	vec3 world = MODEL_MATRIX[3].xyz;
	uint id = uint(INSTANCE_CUSTOM.z);
	bool alive = INSTANCE_CUSTOM.x >= 0.0 && INSTANCE_CUSTOM.x < INSTANCE_CUSTOM.y;
	// A longer random lifetime plays the same tracks more slowly.
	float age = INSTANCE_CUSTOM.x * float(duration) / max(INSTANCE_CUSTOM.y, 1.0);
	if (still) {
		id = uint(seed) * 7919u;
		alive = true;
		world = (MODEL_MATRIX * vec4(-pivot, 1.0)).xyz;
		age = TIME * 30.0;
		if (age > loop_range.y) {
			age = loop_range.x + mod(age - loop_range.x, max(loop_range.y - loop_range.x, 1.0));
		}
	}
	age = clamp(age, 0.0, float(duration));

	vec4 color = texelFetch(tracks, ivec2(int(age), 6 * row), 0) * COLOR;
	tint = vec4(ADDITIVE ? color.rgb : to_linear(color.rgb), color.a);
	vec4 scale_travel = sample_track(1, age);
	vec4 angle_fall = sample_track(2, age);
	vec4 scroll = sample_track(3, age);
#ifdef DISTORT
	strength = sample_track(4, age).y;
#endif

	// World displacement of the last tick, used to stretch streaks along their path.
	vec3 motion = vec3(0.0);
	if (streak) {
		vec4 before = sample_track(1, max(age - 1.0, 0.0));
		vec4 fallen = sample_track(2, max(age - 1.0, 0.0));
		motion = MODEL_MATRIX[0].xyz * (scale_travel.w - before.w);
		motion.y += angle_fall.w - fallen.w;
	}

	vec3 grown = vec3(random(id + 8u), random(id + 9u), random(id + 10u)) * scale_random;
	vec3 size = scale_travel.xyz + vec3(grown[scale_pick.x], grown[scale_pick.y], grown[scale_pick.z]);
	if (stretchable) {
		size *= stretch;
	}
	vec3 angles = angle_fall.xyz
			+ vec3(random(id + 11u), random(id + 12u), random(id + 13u)) * rotation_random;

	vec3 point = VERTEX;
	if (morph) {
		point = mix(point, CUSTOM0.xyz, sample_track(4, age).x);
	}
	if (is_mesh) {
		point = rotate_local(point * size, angles);
		if (billboard == 1) {
			// The mesh keeps its X and Y axes on the screen (PPU 0x5782e0).
			VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz + point;
		} else {
			VERTEX = (VIEW_MATRIX * vec4(world + emitter_basis * point, 1.0)).xyz;
		}
		second_uv = UV + scroll.zw;
		second_amount = sample_track(4, age).z;
		second_alpha = sample_track(4, age).w;
#ifdef GLOSS
		vec4 relief = sample_track(5, age);
		normal_uv = UV + relief.xy;
		normal_warp = relief.z;
		vec3 surface = rotate_local(NORMAL / max(abs(size), vec3(0.001)), angles);
		if (billboard != 1) {
			surface = mat3(VIEW_MATRIX) * emitter_basis * surface;
		}
		NORMAL = normalize(surface);
#endif
		UV += scroll.xy;
	} else {
		float frame = min(floor(age * float(frames) / float(duration)), float(frames - 1));
		vec4 rect = region;
		if (frames == 2) {
			rect = frame > 0.0 ? alternate : region;
		} else if (frames > 1) {
			float columns = round(1.0 / region.z);
			rect.xy += vec2(mod(frame, columns), floor(frame / columns)) * region.zw;
		}
		vec2 inset = 0.5 / vec2(textureSize(atlas, 0));
		int mirrored = int(random(id + 7u) * 4.0) & uv_flip;
		vec2 corner = mix(UV, 1.0 - UV, vec2(ivec2(mirrored & 1, mirrored >> 1)));
		UV = rect.xy + inset + corner * (rect.zw - 2.0 * inset);
		int negated = int(random(id + 14u) * 8.0) & flip;
		angles *= 1.0 - 2.0 * vec3(ivec3(negated & 1, (negated >> 1) & 1, negated >> 2));
		point = scale_first ? rotate_local(point * size, angles) : rotate_local(point, angles) * size;
		bool moving = length(motion) > 0.0001;
		if (points) {
			// Square screen point of diameter size.x, between one pixel and the console limit.
			vec3 centre = (VIEW_MATRIX * vec4(world, 1.0)).xyz;
			float span = 2.0 * max(-centre.z, 0.0) / abs(PROJECTION_MATRIX[1][1]);
			float diameter = clamp(size.x * 0.01, span / VIEWPORT_SIZE.y, span * POINT_LIMIT);
			VERTEX = centre + vec3(sign(VERTEX.xy) * 0.5 * abs(diameter), 0.0);
		} else if (billboard == 0) {
			VERTEX = (VIEW_MATRIX * vec4(world + emitter_basis * point, 1.0)).xyz;
		} else if (billboard == 3) {
			vec3 up = moving ? normalize(motion) : vec3(0.0, 1.0, 0.0);
			vec3 to_camera = CAMERA_POSITION_WORLD - world;
			vec3 right = cross(up, to_camera);
			right = dot(right, right) > 0.0001 ? normalize(right) : INV_VIEW_MATRIX[0].xyz;
			vec3 offset = right * point.x + up * point.y + normalize(cross(right, up)) * point.z;
			VERTEX = (VIEW_MATRIX * vec4(world + offset, 1.0)).xyz;
		} else {
			vec2 on_screen = (mat3(VIEW_MATRIX) * motion).xy;
			if (moving && length(on_screen) > 0.0001) {
				vec2 up = normalize(on_screen);
				point.xy = mat2(vec2(up.y, -up.x), up) * point.xy;
			}
			VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz + point;
		}
		NORMAL = vec3(0.0, 0.0, 1.0);
	}
	if (!alive) {
		VERTEX = vec3(0.0);
	}
}

void fragment() {
#ifdef DISTORT
	vec4 pixel = texture(atlas, UV);
	// Screen UV offset of the heat haze (inferred from the captured PS3 fragment programs).
	ALBEDO = textureLod(screen, SCREEN_UV + (pixel.bg * 2.0 - 1.0) * strength, 0.0).rgb;
	ALPHA = pixel.a * tint.a;
#else
	vec4 pixel;
	float blend_gamma = 1.0;
#ifdef GLOSS
	vec2 relief_uv = normal_uv;
#endif
	// PS3 fragment programs of the VFX shader bank.
	if (uv_mode == 3) {
		vec4 offsets = texture(warp, second_uv);
		pixel = texture(atlas, UV + (offsets.bg - 0.5) * second_amount);
		pixel.a *= offsets.a;
#ifdef GLOSS
		// The same offsets move the normal map (program 64 of the bank).
		relief_uv += (offsets.bg - 0.5) * normal_warp;
#endif
	} else if (uv_mode == 1) {
		pixel = mix(texture(atlas, UV), texture(atlas2, second_uv), second_amount);
	} else if (uv_mode == 2) {
		vec4 first = texture(atlas, UV);
		vec4 other = texture(atlas2, second_uv);
		pixel = vec4(mix(first.rgb, other.rgb, second_amount), mix(first.a, other.a, second_alpha));
	} else {
		pixel = texture(atlas, UV);
	}
	if (ADDITIVE) {
		// The console adds sRGB values. Adding the same light in linear space washes glows out.
		vec3 light = to_linear(to_srgb(pixel.rgb) * tint.rgb * pixel.a * tint.a);
		float peak = max(light.r, max(light.g, light.b));
		float warmth = (light.r - light.b) / max(peak, 0.0001);
		float weight = smoothstep(0.05, 0.4, peak) * smoothstep(0.1, 0.5, warmth);
		ALBEDO = light * mix(vec3(1.0), fire_balance, weight);
		ALPHA = 1.0;
	} else {
		ALBEDO = pixel.rgb * tint.rgb;
		ALPHA = pixel.a * tint.a;
#if CURRENT_RENDERER != RENDERER_COMPATIBILITY
		// Exact for black. Fades out for brighter colours, which linear blending favours.
		float light = dot(to_srgb(ALBEDO), vec3(0.2126, 0.7152, 0.0722));
		blend_gamma = mix(DARK_GAMMA, 1.0, smoothstep(0.05, 0.3, light));
#endif
	}
#ifdef GLOSS
	// Both sides are drawn, and the source meshes have no reliable winding.
	vec3 surface = normalize(NORMAL);
	surface *= dot(surface, VIEW) < 0.0 ? -1.0 : 1.0;
	if (has_normal) {
		vec2 bump = texture(normal_map, relief_uv).rg * 2.0 - 1.0;
		// Build the tangent frame from screen derivatives, the meshes have none.
		vec3 across = cross(dFdy(VERTEX), surface);
		vec3 along = cross(surface, dFdx(VERTEX));
		vec3 tangent = across * dFdx(UV).x + along * dFdy(UV).x;
		vec3 binormal = across * dFdx(UV).y + along * dFdy(UV).y;
		float scale = inversesqrt(max(max(dot(tangent, tangent), dot(binormal, binormal)), 1e-12));
		surface = normalize((tangent * bump.x + binormal * bump.y) * scale
				+ surface * sqrt(max(1.0 - dot(bump, bump), 0.0)));
	}
	NORMAL = surface;
	particle_color = tint.rgb;
	matter = pixel.rgb;
#else
	// Particles have no surface normals. Lit variants face the viewer on both sides.
	NORMAL = VIEW;
#endif
#endif
#ifdef SOFT
	float depth = textureLod(depth_texture, SCREEN_UV, 0.0).r;
#if CURRENT_RENDERER == RENDERER_COMPATIBILITY
	vec3 ndc = vec3(SCREEN_UV, depth) * 2.0 - 1.0;
#else
	vec3 ndc = vec3(SCREEN_UV * 2.0 - 1.0, depth);
#endif
	vec4 behind = INV_PROJECTION_MATRIX * vec4(ndc, 1.0);
	float fade = clamp((VERTEX.z - behind.z / behind.w) / soft_distance, 0.0, 1.0);
	if (ADDITIVE) {
		ALBEDO *= fade;
	} else {
		ALPHA *= fade;
	}
#endif
#ifndef DISTORT
	if (!ADDITIVE) {
		ALPHA = 1.0 - pow(1.0 - clamp(ALPHA, 0.0, 1.0), blend_gamma);
	}
#endif
}

#ifdef GLOSS
void light() {
	vec3 energy = ATTENUATION * LIGHT_COLOR / PI;
	DIFFUSE_LIGHT += clamp(dot(NORMAL, LIGHT), 0.0, 1.0) * energy;
	float facing = dot(NORMAL, normalize(LIGHT + VIEW));
	if (has_highlight) {
		// The console adds it to the texture, under the particle colour.
		SPECULAR_LIGHT += texture(highlight_ramp, vec2(0.5 * facing + 0.5, 0.5)).rgb * particle_color * energy;
	}
	if (has_normal) {
		// The console multiplies this highlight by the texture, without the particle
		// colour: texture * (colour + light * highlight).
		SPECULAR_LIGHT += matter * pow(max(facing, 0.0), gloss_power) * energy;
	}
}
#endif
