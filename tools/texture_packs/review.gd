extends SceneTree

func _initialize():
    call_deferred("review")

func review():
    var base = ProjectSettings.globalize_path("res://").path_join("../").simplify_path()
    var gltf = GLTFDocument.new()
    var state = GLTFState.new()
    var err = gltf.append_from_file(base.path_join("../decoded/map/map513/map513.glb"), state)
    if err != OK:
        quit(1)
        return
    var scene = gltf.generate_scene(state)
    root.add_child(scene)
    var camera = Camera3D.new()
    root.add_child(camera)
    var light = DirectionalLight3D.new()
    camera.add_child(light)
    light.rotation_degrees = Vector3(-18, 30, 0)
    light.light_energy = 1.65
    var env = Environment.new()
    env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
    env.ambient_light_color = Color.WHITE
    env.ambient_light_energy = 0.48
    camera.environment = env
    var surfaces = []
    var largest = 0.0
    var center = Vector3.ZERO
    var normal = Vector3.UP
    for node in scene.find_children("*", "MeshInstance3D", true, false):
        for i in node.mesh.get_surface_count():
            var mat = node.mesh.surface_get_material(i)
            if mat.resource_name != "colladafxShader207":
                continue
            surfaces.append([node, i, mat])
            var a = node.mesh.surface_get_arrays(i)
            var ids = a[Mesh.ARRAY_INDEX]
            var v = a[Mesh.ARRAY_VERTEX]
            for k in range(0, ids.size(), 3):
                var p = node.to_global(v[ids[k]])
                var q = node.to_global(v[ids[k+1]])
                var r = node.to_global(v[ids[k+2]])
                var area = (q-p).cross(r-p).length()
                if area > largest:
                    largest = area
                    center = (p+q+r)/3
                    normal = (r-p).cross(q-p).normalized()
    print("Selected ", surfaces.size(), " surfaces at ", center, " normal ", normal)
    if surfaces.is_empty():
        quit(1)
        return
    var up = Vector3.UP if abs(normal.y)<0.95 else Vector3.FORWARD
    camera.position = center + normal * 1.3 + normal.cross(up)*0.35
    camera.look_at(center, up)
    for key in ["Original","x2/Lanczos","x2/Real-ESRGAN","x2/RealESRNet","x2/SwinIR","x2/UltraSharp","x2/Siax","x4/Lanczos","x4/Real-ESRGAN","x4/RealESRNet","x4/SwinIR","x4/UltraSharp","x4/Siax"]:
        if key != "Original":
            var path = base.path_join(key + "/29.png")
            if not FileAccess.file_exists(path):
                continue
            var image = Image.load_from_file(path)
            image.generate_mipmaps()
            var texture = ImageTexture.create_from_image(image)
            for s in surfaces:
                var mat = s[2].duplicate()
                mat.albedo_texture = texture
                s[0].set_surface_override_material(s[1], mat)
        for frame in 4:
            await RenderingServer.frame_post_draw
        root.get_texture().get_image().save_png(base.path_join("render/"+key.replace("/", "-")+".png"))
    quit()
