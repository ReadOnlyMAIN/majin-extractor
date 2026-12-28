shader_type particles;
render_mode disable_velocity, disable_force;
// Tar strands hanging from a joint. Each one grows on its joint, breaks off, then falls in
// world space. The timing is fitted on a console capture (three strands, a few ticks apart).
// CUSTOM gives the drawn length in metres, the opacity and the age in ticks to the draw shader.

uniform float spread = 0.03; // distance of the strands to the joint, in metres
uniform float strand_length = 0.62;

const float TICKS = 30.0;
const float GROWTH = 32.0; // ticks before a strand breaks off
const float STAGGER = 3.0;
const float SHRINK = 12.0; // ticks after which a falling strand has its final length
const float LEFT = 0.3; // part of the length kept by a falling strand
const float GRAVITY = 9.8;

float random(uint n) {
	n = (n ^ 61u) ^ (n >> 16u);
	n *= 9u;
	n ^= n >> 4u;
	n *= 668265261u;
	n ^= n >> 15u;
	return float(n & 16777215u) / 16777216.0;
}

void start() {
	uint id = NUMBER * 131u + RANDOM_SEED;
	float turn = (float(INDEX) + 0.6 * random(id)) * TAU / 3.0;
	// Horizontal offset from the joint, and the full length of this strand.
	USERDATA1 = vec4(cos(turn) * spread, 0.0, sin(turn) * spread, strand_length * mix(0.85, 1.1, random(id + 1u)));
	TRANSFORM = mat4(1.0);
	CUSTOM = vec4(0.0, 0.0, -STAGGER * float(INDEX) - 4.0 * random(id + 2u), 0.0);
}

void process() {
	float age = CUSTOM.z + DELTA * TICKS;
	float fall = max(age - GROWTH, 0.0);
	float whole = USERDATA1.w;
	if (fall == 0.0) {
		// The strand stays on its joint while it grows.
		USERDATA2.xyz = EMISSION_TRANSFORM[3].xyz + USERDATA1.xyz;
	}
	float size = whole * smoothstep(0.0, GROWTH, age) * mix(1.0, LEFT, smoothstep(0.0, SHRINK, fall));
	float seconds = fall / TICKS;
	// The broken end shrinks towards the drop at the bottom, which falls freely.
	float top = fall > 0.0 ? whole - size + 0.5 * GRAVITY * seconds * seconds : 0.0;
	TRANSFORM[3].xyz = USERDATA2.xyz - vec3(0.0, top, 0.0);
	CUSTOM = vec4(size, smoothstep(0.0, 3.0, age) * (1.0 - smoothstep(20.0, 25.0, fall)), age, 0.0);
	if (fall > 25.0) {
		ACTIVE = false;
	}
}
