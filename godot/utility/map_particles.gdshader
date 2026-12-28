shader_type particles;
render_mode disable_velocity, disable_force;
// Births and moves the particles of the SQB emitter nodes (types 4, 5 and 6) in world
// space: once born, a particle does not follow its emitter. map_vfx.gdshader draws them.
// Times are source ticks (30 per second), lengths are metres.
// CUSTOM holds the age (negative before the birth), the life and the random identity.

uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform int seed;
uniform int row;
uniform int duration;
uniform int lifetime; // duration plus the random extra lifetime
uniform vec2 speed; // base and random part, per tick
uniform vec2 radius; // base and random part
uniform vec3 scale_axes = vec3(1.0);
uniform vec2 angle_offset; // pitch, yaw of the spawn position
uniform vec2 angle_range;
uniform vec2 heading_offset; // pitch, yaw of the velocity
uniform vec2 heading_range;
uniform int direction_mode; // 0 radial, 1 independent, 2 relative, 3 forward
uniform vec3 pivot; // node origin, for meshes authored away from their emitter
uniform bool centred; // centre the spawn sector on the emitter
uniform vec4 shade = vec4(1.0); // multiplies the colour tracks
uniform bool streak; // give the velocity to the draw shader in place of the basis
// Looping particles repeat these ticks until interp_to_end is raised, then play the tail.
uniform bool persistent;
uniform vec2 loop_range;
// Ticks between two births of an emitter, and wait before each of them.
uniform float interval;
uniform float delay;
// Particles born with (or at the death of) a parent replay its birth. Zero for others.
uniform int burst;
uniform bool at_death;
uniform int parent_seed;
uniform int parent_row;
uniform int parent_duration;
uniform int parent_lifetime;
uniform vec2 parent_speed;
uniform vec2 parent_radius;
uniform vec3 parent_scale_axes = vec3(1.0);
uniform vec2 parent_angle_offset;
uniform vec2 parent_angle_range;
uniform vec2 parent_heading_offset;
uniform vec2 parent_heading_range;
uniform int parent_direction_mode;

float random(uint n) {
	n = (n ^ 61u) ^ (n >> 16u);
	n *= 9u;
	n ^= n >> 4u;
	n *= 668265261u;
	n ^= n >> 15u;
	return float(n & 16777215u) / 16777216.0;
}

// The identity goes through a float of CUSTOM, which holds 24 exact bits.
uint identity(uint base, int layer, uint slot) {
	return (base + uint(layer) * 7919u + slot * 131u) & 16777215u;
}

// Forward is +Z. A negative pitch points up.
vec3 spherical(float pitch, float yaw) {
	return vec3(cos(pitch) * sin(yaw), -sin(pitch), cos(pitch) * cos(yaw));
}

// Distance travelled per unit of speed, and height gained, after some ticks of a track.
vec2 path(int track, float ticks, int length_) {
	float age = clamp(ticks, 0.0, float(length_));
	int tick = int(age);
	int next = min(tick + 1, length_);
	return vec2(
			mix(texelFetch(tracks, ivec2(tick, 6 * track + 1), 0).w, texelFetch(tracks, ivec2(next, 6 * track + 1), 0).w, fract(age)),
			mix(texelFetch(tracks, ivec2(tick, 6 * track + 2), 0).w, texelFetch(tracks, ivec2(next, 6 * track + 2), 0).w, fract(age)));
}

// A longer random lifetime plays the same tracks more slowly.
float draw_life(uint id, int base, int longest) {
	return float(base) + floor(random(id) * float(longest - base + 1));
}

void birth(uint id, vec2 reach, vec3 axes, vec2 offset, vec2 range, vec2 heading, vec2 spread,
		int mode, vec2 pace, out vec3 origin, out vec3 motion) {
	vec2 angle = offset + (vec2(random(id + 1u), random(id + 2u)) - 0.5) * range;
	vec3 outward = spherical(angle.x, angle.y);
	origin = outward * (reach.x + random(id + 3u) * reach.y) * axes;
	vec2 wobble = (vec2(random(id + 4u), random(id + 5u)) - 0.5) * spread;
	vec3 direction = vec3(0.0, 0.0, 1.0);
	if (mode == 0) {
		direction = dot(origin, origin) > 0.0 ? normalize(origin) : outward;
	} else if (mode == 1) {
		direction = spherical(heading.x + wobble.x, heading.y + wobble.y);
	} else if (mode == 2) {
		vec2 turned = angle + heading + wobble;
		direction = spherical(turned.x, turned.y);
	}
	motion = direction * (pace.x + random(id + 6u) * pace.y);
}

void start() {
	uint slot = persistent ? INDEX : NUMBER;
	uint id = identity(RANDOM_SEED, seed, slot);
	float wait = delay;
	float fallen = 0.0;
	vec3 local;
	vec3 motion;
	birth(id, radius, scale_axes, angle_offset, angle_range, heading_offset, heading_range,
			direction_mode, speed, local, motion);
	if (centred) {
		// The console places this patch ahead of its camera: centre it on the emitter.
		local -= spherical(angle_offset.x, angle_offset.y) * (radius.x + 0.5 * radius.y) * scale_axes;
	}
	if (burst > 0) {
		uint siblings = uint(burst);
		uint parent = identity(RANDOM_SEED, parent_seed, slot / siblings);
		vec3 parent_origin;
		vec3 parent_motion;
		birth(parent, parent_radius, parent_scale_axes, parent_angle_offset, parent_angle_range,
				parent_heading_offset, parent_heading_range, parent_direction_mode, parent_speed,
				parent_origin, parent_motion);
		local += parent_origin;
		// Godot spreads the births: wait for the last sibling so that all appear together.
		wait += float(siblings - 1u - slot % siblings) / float(siblings) * interval;
		if (at_death) {
			vec2 travelled = path(parent_row, float(parent_duration), parent_duration);
			local += parent_motion * travelled.x;
			fallen = travelled.y;
			wait += draw_life(parent, parent_duration, parent_lifetime);
		}
	}
	mat3 axes = mat3(EMISSION_TRANSFORM);
	vec3 velocity = axes * motion;
	TRANSFORM = EMISSION_TRANSFORM;
	TRANSFORM[3].xyz = (EMISSION_TRANSFORM * vec4(local - pivot, 1.0)).xyz + vec3(0.0, fallen, 0.0);
	if (streak) {
		// Camera facing sprites do not use the emitter axes.
		TRANSFORM[0].xyz = velocity;
	}
	USERDATA1 = vec4(velocity, 0.0);
	COLOR = shade;
	CUSTOM = vec4(-wait, persistent ? float(duration) : draw_life(id, duration, lifetime), float(id), 0.0);
}

void process() {
	float age = CUSTOM.x;
	float next = age + DELTA * 30.0;
	if (persistent) {
		if (INTERPOLATE_TO_END <= 0.0 && next > loop_range.y) {
			next = loop_range.x + mod(next - loop_range.x, max(loop_range.y - loop_range.x, 1.0));
		}
	} else {
		float pace = float(duration) / CUSTOM.y;
		vec2 moved = path(row, next * pace, duration) - path(row, age * pace, duration);
		TRANSFORM[3].xyz += USERDATA1.xyz * moved.x + vec3(0.0, moved.y, 0.0);
	}
	CUSTOM.x = next;
	if (next >= CUSTOM.y) {
		ACTIVE = false;
	}
}
