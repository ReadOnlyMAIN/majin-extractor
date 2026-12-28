shader_type spatial;
render_mode skip_vertex_transform, cull_disabled, depth_draw_never;
// Draws the strands moved by chr300_drips_process.gdshader, on a 1 x 1 quad.

uniform sampler2D strand : source_color, repeat_disable, filter_linear_mipmap;
uniform float width = 0.034; // metres; the strand fills about half of the sprite
uniform float tint = 1.0; // fitted on the console capture, like the opacity
varying float opacity;

void vertex() {
	vec3 origin = MODEL_MATRIX[3].xyz;
	// Hang along the world Y axis and turn around it to face the camera.
	vec3 view = CAMERA_POSITION_WORLD - origin;
	vec3 right = cross(vec3(0.0, 1.0, 0.0), view);
	right = dot(right, right) < 0.0001 ? vec3(1.0, 0.0, 0.0) : normalize(right);
	float side = UV.x * 2.0 - 1.0;
	vec3 point = origin + right * side * 0.5 * width - vec3(0.0, UV.y * INSTANCE_CUSTOM.x, 0.0);
	VERTEX = (VIEW_MATRIX * vec4(point, 1.0)).xyz;
	// Normals lean to the edges, so that the flat strand shades like a wet thread.
	vec3 forward = cross(right, vec3(0.0, 1.0, 0.0));
	NORMAL = normalize(mat3(VIEW_MATRIX) * (forward + right * side));
	opacity = INSTANCE_CUSTOM.y;
}

void fragment() {
	// The sprite lies along U, its thin end on the left.
	vec4 texel = texture(strand, vec2(UV.y, UV.x));
	// The capture shows neutral grey strands, the sprite is violet.
	ALBEDO = mix(texel.rgb, vec3(dot(texel.rgb, vec3(0.2126, 0.7152, 0.0722))), 0.8) * tint;
	ALPHA = texel.a * opacity * 0.85;
	ROUGHNESS = 0.28;
	NORMAL = normalize(NORMAL);
}
