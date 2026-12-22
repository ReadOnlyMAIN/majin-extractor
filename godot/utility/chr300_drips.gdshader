shader_type spatial;
render_mode cull_disabled, depth_draw_never;

uniform sampler2D strand : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D strand_normal : repeat_enable, filter_linear_mipmap;
uniform sampler2D curve : repeat_disable, filter_nearest;
instance uniform float phase = 0.0;
varying float frame;

void vertex() {
    // Stay vertical as the source joint rotates. Face the camera around world Y.
    vec3 right = cross(vec3(0.0, 1.0, 0.0), INV_VIEW_MATRIX[2].xyz);
    right = dot(right, right) < 0.0001 ? vec3(1.0, 0.0, 0.0) : normalize(right);
    vec3 up = vec3(0.0, 1.0, 0.0);
    mat4 billboard = mat4(vec4(right, 0.0), vec4(up, 0.0), vec4(cross(right, up), 0.0), MODEL_MATRIX[3]);
    MODELVIEW_MATRIX = VIEW_MATRIX * billboard;
    MODELVIEW_NORMAL_MATRIX = mat3(MODELVIEW_MATRIX);
    VERTEX.y -= abs(VERTEX.y);
    frame = mod(TIME * 30.0 + phase * 66.0, 66.0);
}

void fragment() {
    // Stretch from the anchor, pinch off, then accelerate the detached tips.
    float lane = floor(UV.x * 3.0);
    float age = frame - 3.0 * lane;
    float fall = max(0.0, age - 30.0) / 30.0;
    float length = 0.62 + 0.08 * sin(lane * 4.0 + phase * 6.283185);
    float tip = length * smoothstep(0.0, 34.0, age) + 4.9 * fall * fall;
    float tail = smoothstep(29.0, 35.0, age) * (tip - 0.11);
    vec2 uv = vec2(UV.y - frame * 0.006, 0.27 + UV.x * 0.36);
    vec4 texel = texture(strand, uv);
    vec4 key = texture(curve, vec2((frame + 0.5) / 66.0, 0.5));
    float opacity = smoothstep(0.0, 0.015, tip - UV.y) * smoothstep(-0.01, 0.0, UV.y - tail);
    opacity *= smoothstep(0.0, 0.07, min(UV.x, 1.0 - UV.x));
    ALPHA = texel.a * key.a * opacity;
    ALBEDO = texel.rgb * key.rgb;
    vec2 xy = texture(strand_normal, uv).rg * 2.0 - 1.0;
    NORMAL_MAP = vec3(vec2(xy.y, -xy.x) * 0.5 + 0.5, 1.0);
    ROUGHNESS = 0.28;
}
