shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, skip_vertex_transform, blend_mix;
// Stateless replay of PS3 SQB particle nodes. Each instance is one particle slot.
// Times are source ticks (30 per second), lengths are metres.

uniform sampler2D atlas : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform int seed;
uniform int row;
uniform int duration;
uniform int lifetime; // duration plus the random extra lifetime
uniform float period; // ticks between two births of the same slot
uniform int amount; // slots of the emitter that times the births
uniform vec2 speed; // base and random part, per tick
uniform vec2 radius; // base and random part
uniform vec3 scale_axes;
uniform vec2 angle_offset; // pitch, yaw of the spawn position
uniform vec2 angle_range;
uniform vec2 heading_offset; // pitch, yaw of the velocity
uniform vec2 heading_range;
uniform int direction_mode; // 0 radial, 1 independent, 2 relative, 3 forward
uniform int billboard; // 0 world, 1 camera, 3 vertical axis
uniform int align; // 0 none, otherwise follow the velocity
uniform int axes; // rotation mask: 1 X, 2 Y, 4 Z
uniform vec3 scale_random; // added to the scale tracks, drawn at birth
uniform vec3 rotation_random; // added to the rotation tracks, drawn at birth
uniform ivec3 scale_pick = ivec3(0, 1, 2); // random scale value used by each axis
// Children born with a parent particle replay its births. Zero for other layers.
uniform int burst;
uniform int parent_seed;
uniform vec2 parent_radius;
uniform vec3 parent_scale_axes;
uniform vec2 parent_angle_offset;
uniform vec2 parent_angle_range;
uniform int flip; // rotation axes that may be negated: 1 X, 2 Y, 4 Z
uniform int uv_flip; // texture axes that may be mirrored: 1 U, 2 V
uniform bool scale_first; // scale the corners before rotating them
uniform vec4 region;
uniform vec4 alternate;
uniform int frames;
uniform bool is_mesh;
uniform bool morph;
uniform bool sky;
uniform bool persistent;
uniform vec2 loop_range;
// Sky sequences sit behind the level. Scaling distance and size keeps their screen footprint.
const float SKY_SCALE = 20.0;
// The converter enables this in the additive variant.
const bool ADDITIVE = false;
varying vec4 tint;

float random(uint n) {
	n = (n ^ 61u) ^ (n >> 16u);
	n *= 9u;
	n ^= n >> 4u;
	n *= 668265261u;
	n ^= n >> 15u;
	return float(n & 16777215u) / 16777216.0;
}

// Forward is +Z. A negative pitch points up.
vec3 spherical(float pitch, float yaw) {
	return vec3(cos(pitch) * sin(yaw), -sin(pitch), cos(pitch) * cos(yaw));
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
	ivec2 key = ivec2(tick, 5 * row + texel);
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
	int phase_seed = burst > 0 ? parent_seed : seed;
	int slot = burst > 0 ? INSTANCE_ID / burst : INSTANCE_ID;
	float time = TIME * 30.0 + random(uint(phase_seed)) * period + float(slot) * period / float(amount);
	float cycle = floor(time / period);
	float elapsed = mod(time, period);
	uint id = uint(seed) * 7919u + uint(INSTANCE_ID) * 131u + uint(persistent ? 0.0 : cycle) * 104729u;
	uint parent_id = uint(parent_seed) * 7919u + uint(slot) * 131u + uint(cycle) * 104729u;
	// A longer random lifetime plays the same tracks more slowly.
	float life = float(duration) + floor(random(id) * float(lifetime - duration + 1));
	float age = elapsed * float(duration) / life;
	bool alive = elapsed < life;
	if (persistent) {
		age = TIME * 30.0;
		if (age > loop_range.y) {
			age = loop_range.x + mod(age - loop_range.x, max(loop_range.y - loop_range.x, 1.0));
		}
		alive = true;
	}
	age = clamp(age, 0.0, float(duration));

	vec4 color = texelFetch(tracks, ivec2(int(age), 5 * row), 0) * COLOR;
	tint = vec4(ADDITIVE ? color.rgb : to_linear(color.rgb), color.a);
	vec4 scale_travel = sample_track(1, age);
	vec4 angle_fall = sample_track(2, age);
	vec4 scroll = sample_track(3, age);

	vec2 spread = vec2(random(id + 1u), random(id + 2u)) - 0.5;
	vec2 position_angle = angle_offset + spread * angle_range;
	vec3 outward = spherical(position_angle.x, position_angle.y);
	vec3 origin = outward * (radius.x + random(id + 3u) * radius.y) * scale_axes;
	vec2 wobble = (vec2(random(id + 4u), random(id + 5u)) - 0.5) * heading_range;
	vec3 direction = vec3(0.0, 0.0, 1.0);
	if (direction_mode == 0) {
		direction = dot(origin, origin) > 0.0 ? normalize(origin) : outward;
	} else if (direction_mode == 1) {
		direction = spherical(heading_offset.x + wobble.x, heading_offset.y + wobble.y);
	} else if (direction_mode == 2) {
		vec2 heading = position_angle + heading_offset + wobble;
		direction = spherical(heading.x, heading.y);
	}
	float velocity = speed.x + random(id + 6u) * speed.y;
	vec3 local = origin + direction * velocity * scale_travel.w;
	if (burst > 0) {
		vec2 parent_spread = vec2(random(parent_id + 1u), random(parent_id + 2u)) - 0.5;
		vec2 parent_angle = parent_angle_offset + parent_spread * parent_angle_range;
		local += spherical(parent_angle.x, parent_angle.y)
				* (parent_radius.x + random(parent_id + 3u) * parent_radius.y) * parent_scale_axes;
	}

	mat3 emitter_basis = mat3(MODEL_MATRIX);
	vec3 world = (MODEL_MATRIX * vec4(local, 1.0)).xyz;
	if (sky) {
		world = CAMERA_POSITION_WORLD + emitter_basis * local * SKY_SCALE;
	}
	world.y += angle_fall.w;
	// World velocity of this tick, used to stretch streaks along their path.
	vec4 before = sample_track(1, max(age - 1.0, 0.0));
	vec4 fallen = sample_track(2, max(age - 1.0, 0.0));
	vec3 motion = emitter_basis * direction * velocity * (scale_travel.w - before.w);
	motion.y += angle_fall.w - fallen.w;

	vec3 grown = vec3(random(id + 8u), random(id + 9u), random(id + 10u)) * scale_random;
	vec3 size = scale_travel.xyz + vec3(grown[scale_pick.x], grown[scale_pick.y], grown[scale_pick.z]);
	vec3 angles = angle_fall.xyz
			+ vec3(random(id + 11u), random(id + 12u), random(id + 13u)) * rotation_random;

	vec3 point = VERTEX;
	if (morph) {
		point = mix(point, CUSTOM0.xyz, sample_track(4, age).x);
	}
	if (is_mesh) {
		point *= size;
		point = rotate_local(point, angles);
		if (billboard == 1) {
			// The mesh keeps its X and Y axes on the screen (PPU 0x5782e0).
			VERTEX = (VIEW_MATRIX * vec4(world, 1.0)).xyz + point;
		} else {
			VERTEX = (VIEW_MATRIX * vec4(world + emitter_basis * point, 1.0)).xyz;
		}
		UV += scroll.xy + scroll.zw;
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
		if (sky) {
			point *= SKY_SCALE;
		}
		bool streak = align != 0 && length(motion) > 0.0001;
		if (billboard == 0) {
			VERTEX = (VIEW_MATRIX * vec4(world + emitter_basis * point, 1.0)).xyz;
		} else if (billboard == 3) {
			vec3 up = streak ? normalize(motion) : vec3(0.0, 1.0, 0.0);
			vec3 to_camera = CAMERA_POSITION_WORLD - world;
			vec3 right = cross(up, to_camera);
			right = dot(right, right) > 0.0001 ? normalize(right) : INV_VIEW_MATRIX[0].xyz;
			vec3 offset = right * point.x + up * point.y + normalize(cross(right, up)) * point.z;
			VERTEX = (VIEW_MATRIX * vec4(world + offset, 1.0)).xyz;
		} else {
			vec2 on_screen = (mat3(VIEW_MATRIX) * motion).xy;
			if (streak && length(on_screen) > 0.0001) {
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
	vec4 pixel = texture(atlas, UV);
	if (ADDITIVE) {
		// The console adds sRGB values. Adding the same light in linear space washes glows out.
		ALBEDO = to_linear(to_srgb(pixel.rgb) * tint.rgb * pixel.a * tint.a);
		ALPHA = 1.0;
	} else {
		ALBEDO = pixel.rgb * tint.rgb;
		ALPHA = pixel.a * tint.a;
	}
	// Particles have no surface normals. Lit variants face the viewer on both sides.
	NORMAL = VIEW;
}
