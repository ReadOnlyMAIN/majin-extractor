shader_type spatial;
render_mode unshaded, blend_add, depth_draw_never, cull_disabled, fog_disabled;

uniform sampler2D flare : repeat_disable, filter_linear_mipmap;
uniform sampler2D layers : repeat_disable, filter_nearest;
uniform float gain : hint_range(0.0, 8.0) = 2.2;

void vertex() {
    MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1],
        INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}

void fragment() {
    // Loop the sustained keys, excluding the spawn and release ramps.
    float frame = 3.0 + mod(TIME * 30.0, 51.0);
    vec2 key = vec2((frame + 0.5) / float(textureSize(layers, 0).x), 0.25);
    vec4 outer = texture(layers, key);
    vec4 inner = texture(layers, key + vec2(0.0, 0.5));
    vec4 halo = texture(flare, UV);
    vec4 core = texture(flare, (UV - 0.5) * 2.0 + 0.5);
    vec3 light = halo.rgb * halo.a * pow(outer.rgb, vec3(1.75)) * outer.a
        + 1.25 * core.rgb * core.a * inner.rgb * inner.a;
    ALBEDO = light * gain;
    ALPHA = 1.0;
}
