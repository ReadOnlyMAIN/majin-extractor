shader_type spatial;
// Translucent map water (PS3 KbWaterModel surfaces). Two normal maps drift over the same
// UVs, bending the reflected room picture (base_texture) and the floor seen through.
// The vertex alpha fades the edges.
render_mode blend_mix, depth_draw_never, specular_schlick_ggx, fog_disabled;

uniform sampler2D base_texture : source_color, repeat_disable, filter_linear_mipmap;
uniform sampler2D normal_texture : hint_normal, repeat_enable, filter_linear_mipmap;
uniform sampler2D wave_texture : hint_normal, repeat_enable, filter_linear_mipmap;
uniform sampler2D screen_texture : hint_screen_texture, repeat_disable, filter_linear;
// UV per second. The console scroll speeds, depth and mix are not decoded.
uniform vec2 flow = vec2(-0.05, 0.08);
uniform vec2 wave_flow = vec2(0.07, 0.03);
uniform float wave_depth = 0.6;
uniform float refraction = 0.04;
uniform float reflectivity : hint_range(0.0, 1.0) = 0.65;

void fragment() {
	vec2 first = texture(normal_texture, UV + TIME * flow).rg;
	vec2 second = texture(wave_texture, UV + TIME * wave_flow).rg;
	vec2 slope = first + second - 1.0;
	vec3 bent = normalize(NORMAL + (TANGENT * slope.x + BINORMAL * slope.y) * wave_depth);
	vec3 mirrored = reflect(-VIEW, bent);
	vec3 room = texture(base_texture, mirrored.xy * 0.5 * vec2(1.0, -1.0) + 0.5).rgb * COLOR.rgb;
	vec3 below = textureLod(screen_texture, SCREEN_UV + slope * refraction * COLOR.a, 0.0).rgb;
	ALBEDO = vec3(0.0);
	EMISSION = mix(below, room, reflectivity);
	NORMAL = bent;
	ROUGHNESS = 0.15;
	ALPHA = COLOR.a;
}
