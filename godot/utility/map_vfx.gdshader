shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled, blend_mix;

uniform sampler2D atlas : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform vec4 region;
uniform vec4 alternate;
uniform vec2 span;
uniform vec3 spread;
uniform vec3 axes;
uniform vec3 angles;
uniform vec3 arc;
uniform float pitch_range;
uniform int frames;
uniform int model;
uniform bool morph;
uniform int row;
uniform int duration;
uniform int amount;
uniform bool sky;
uniform float sky_depth;
uniform bool horizontal;
varying vec4 tint;

float noise_id(float n) {
	return fract(sin(n * 17.73) * 4375.5);
}

mat2 rotate_plane(float angle) {
	float c = cos(angle);
	float s = sin(angle);
	return mat2(vec2(c, s), vec2(-s, c));
}

void vertex() {
	float seed = dot(MODEL_MATRIX[3].xyz, vec3(0.13, 0.37, 0.57)) + float(row);
	float cycle = TIME * 30.0 / float(duration) + fract(seed) + float(INSTANCE_ID) / float(amount);
	float age = fract(cycle);
	float id = seed + float(INSTANCE_ID) * 3.0 + floor(cycle) * 43.0;
	vec3 random_pos = vec3(noise_id(id), noise_id(id + 1.0), noise_id(id + 2.0)) * 2.0 - 1.0;
	ivec2 key = ivec2(int(age * float(duration) + 0.5), 4 * row);
	tint = texelFetch(tracks, key, 0) * COLOR;
	vec4 scale_angle = texelFetch(tracks, key + ivec2(0, 1), 0);
	vec4 scroll = texelFetch(tracks, key + ivec2(0, 2), 0);
	vec4 motion = texelFetch(tracks, key + ivec2(0, 3), 0);
	vec3 offset = spread * random_pos;
	offset.xz = rotate_plane(angles.y + random_pos.x * arc.x) * offset.xz;
	offset *= axes;
	vec3 direction = vec3(0.0, 1.0, 0.0);
	if (any(notEqual(axes, vec3(0.0)))) {
		float pitch = arc.y + random_pos.y * pitch_range;
		direction = vec3(0.0, -sin(pitch), cos(pitch));
		direction.xz = rotate_plane(angles.y + random_pos.z * arc.x) * direction.xz;
	}
	offset += motion.x * direction;
	offset.y += motion.y;

	if (model == 0) {
		float frame = floor(age * float(frames));
		float columns = round(1.0 / region.z);
		vec2 cell = vec2(mod(frame, columns), floor(frame / columns));
		vec4 rect = vec4(region.xy + cell * region.zw, region.zw);
		if (frames == 2 && frame > 0.0) {
			rect = alternate;
		}
		vec2 inset = 0.5 / vec2(textureSize(atlas, 0));
		UV = rect.xy + inset + UV * (rect.zw - 2.0 * inset);
		vec2 point = rotate_plane(scale_angle.w) * (VERTEX.xy * span * scale_angle.xy);
		if (horizontal) {
			VERTEX = offset + vec3(point.x, 0.0, point.y);
		} else {
			vec3 center = (MODELVIEW_MATRIX * vec4(offset, 1.0)).xyz;
			if (sky) {
				center = offset + vec3(0.0, 0.0, -sky_depth);
			}
			MODELVIEW_MATRIX = mat4(1.0);
			VERTEX = center + vec3(point, 0.0);
		}
	} else {
		if (morph) {
			VERTEX = mix(VERTEX, CUSTOM0.xyz, motion.z);
		}
		VERTEX *= scale_angle.xyz;
		VERTEX.xz = rotate_plane(motion.w) * VERTEX.xz;
		VERTEX.xy = rotate_plane(scale_angle.w) * VERTEX.xy;
		VERTEX += offset;
		UV += scroll.xy;
		UV += scroll.zw;
	}
}

void fragment() {
	vec4 pixel = texture(atlas, UV);
	ALBEDO = pixel.rgb * tint.rgb;
	ALPHA = pixel.a * tint.a;
}
