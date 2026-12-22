float source_angle(vec2 n) {
    vec2 a = abs(n);
    // Defined fallback for the original reciprocal singularity at the poles.
    float q = min(a.x, a.y) / max(max(a.x, a.y), 0.000001);
    float t = q*q;
    float angle = (((((-0.01348114013671875*t + 0.057464599609375)*t
        - 0.1212158203125)*t + 0.1956787109375)*t
        - 0.3330078125)*t + 1.0)*q;
    if (a.y > a.x) { angle = 1.5703125 - angle; }
    if (n.x < 0.0) { angle = 3.140625 - angle; }
    if (n.y < 0.0) { angle = -angle; }
    return angle;
}

vec3 undo_root_rotation(vec3 v) {
    vec4 q = tar_inverse_rotation;
    return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v);
}

vec2 project_tar(vec3 p, vec3 n) {
    return vec2(0.012500000186264515*(p.x+p.z)
        + (3.1414999961853027+source_angle(n.xz))*0.31831926107406616,
        p.y*0.03333333507180214) + tar_uv_offset.zw + vec2(0.0, TIME * tar_flow_speed);
}

vec3 tar_surface_normal(vec2 uv, vec2 wave_uv, float tar_weight, float perturb_b, float perturb_t) {
    vec3 sampled_base_normal = texture(normal_texture,uv).rgb;
    // The ordinary glTF/Godot exporter flips green for built-in NORMAL_MAP.
    // Recover the source channels before evaluating the original tar equations.
    if (normal_texture_y_converted) { sampled_base_normal.g = 1.0-sampled_base_normal.g; }
    vec3 nb = use_normal_texture
        ? normalize(sampled_base_normal*2.0-1.0) : vec3(0.0,0.0,1.0);
    vec2 bxy = nb.xy * (mat_param1.x + perturb_b);
    // Guard sqrt domain when users supply parameters outside the game range.
    vec3 mixed_normal = normalize(vec3(bxy, sqrt(max(0.000001,1.0000100135803223-dot(bxy,bxy)))));
    if (use_tar_normal_texture) {
        vec3 nt = normalize(texture(tar_normal_texture, wave_uv).rgb*2.0-1.0);
        vec2 txy = nt.xy * (0.5+perturb_t);
        vec3 tar_n = normalize(vec3(txy, sqrt(max(0.000001,1.0-dot(txy,txy)))));
        mixed_normal = normalize(mixed_normal + tar_weight*tar_n);
    }
    return mixed_normal;
}
