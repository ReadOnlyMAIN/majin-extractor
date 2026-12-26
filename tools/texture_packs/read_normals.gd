extends SceneTree
## Read imported normal channels and packed WebP bytes without modifying the project.


func _initialize() -> void:
	var dest := OS.get_cmdline_user_args()[0]
	var scene := (load("res://original_files/decoded/map/map513/map513.glb") as PackedScene).instantiate()
	var materials := {}
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		for index in node.mesh.get_surface_count():
			var mat: StandardMaterial3D = node.mesh.surface_get_material(index)
			if mat.normal_texture:
				materials[mat.resource_name] = mat
	for scale in [2, 4]:
		var path := dest.path_join("../texture-packs/map513-x%d.pck" % scale)
		if not ProjectSettings.load_resource_pack(path, false):
			quit(1)
			return
		var root := "res://texture_packs/map513/x%d/" % scale
		var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(root + "manifest.json"))
		for entry in manifest.textures:
			if entry.role != "normal":
				continue
			var target := dest.path_join("x%d-" % scale + entry.file.get_file())
			var stream := FileAccess.open(target, FileAccess.WRITE)
			stream.store_buffer(FileAccess.get_file_as_bytes(root + entry.file))
			stream.close()
			if scale == 2 and not entry.uses.is_empty():
				var mat: StandardMaterial3D = materials[entry.uses[0].material]
				var image := mat.normal_texture.get_image()
				var format := image.get_format()
				print(entry.source, " ", format, " ", mat.normal_enabled, " ", mat.normal_scale)
				if image.is_compressed() and image.decompress() != OK:
					quit(2)
					return
				image.clear_mipmaps()
				image.save_png(dest.path_join("import-" + entry.source))
	scene.free()
	quit()
