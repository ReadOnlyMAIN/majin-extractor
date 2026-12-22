shader_type spatial;

// Opaque KbTarModel pass 1. Godot supplies the BRDF, lights, fog and reflections.
uniform sampler2D base_texture : source_color, hint_default_white;
uniform sampler2D normal_texture : repeat_enable, filter_linear_mipmap;
uniform sampler2D tar_normal_texture : repeat_enable, filter_linear_mipmap;
uniform bool use_normal_texture = false;
uniform bool normal_texture_y_converted = false;
uniform bool use_tar_normal_texture = false;
uniform bool tar_model_space = true;
uniform float tar_flow_speed = 0.0;
uniform vec4 mat_param1 = vec4(0.5, 0.0, 1.0, -1.0);
uniform vec4 tar_color : source_color = vec4(0.02, 0.015, 0.025, 1.0);
uniform float roughness : hint_range(0.0, 1.0) = 0.23;
uniform float specular : hint_range(0.0, 1.0) = 0.5;
instance uniform vec3 tar_root_local = vec3(0.0);
instance uniform vec4 tar_inverse_rotation = vec4(0.0, 0.0, 0.0, 1.0);
instance uniform vec4 tar_uv_offset = vec4(0.0);
varying vec2 tar_uv;

#include "tar_surface.gdshaderinc"

void vertex() {
    vec3 p = tar_model_space ? undo_root_rotation(VERTEX - tar_root_local)
        : (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
    vec3 n = tar_model_space ? undo_root_rotation(NORMAL) : normalize(MODEL_NORMAL_MATRIX * NORMAL);
    tar_uv = project_tar(p * 100.0, n);
}

void fragment() {
    if (texture(base_texture, UV).a < 0.01) { discard; }
    vec3 n = tar_surface_normal(UV, tar_uv, 1.0, 0.0, 0.0);
    NORMAL = normalize(TANGENT*n.x*mat_param1.z + BINORMAL*n.y*mat_param1.w + NORMAL*n.z);
    ALBEDO = tar_color.rgb;
    ROUGHNESS = roughness;
    SPECULAR = specular;
}
