extends SceneTree
## Inspect imported GLBs before gameplay scripts or Animation Lab overrides run.
## Run with Godot 4.8 --headless --path PROJECT --script /absolute/path/to/this/file.gd.

const DIRECTORY := "res://original_files/decoded/chara/"
const SAMPLERS := [
	&"base_texture", &"utility_texture", &"normal_texture", &"env_sphere_texture",
	&"tar_normal_texture", &"detail_texture", &"detail_normal_texture",
]


func _initialize() -> void:
	var failures := 0
	var models := 0
	for folder in ResourceLoader.list_directory(DIRECTORY):
		if not folder.ends_with("/"):
			continue
		var directory := DIRECTORY.path_join(folder)
		for file in ResourceLoader.list_directory(directory):
			if file.get_extension().to_lower() != "glb":
				continue
			var packed := ResourceLoader.load(directory.path_join(file)) as PackedScene
			if not packed:
				push_error("Cannot load " + file)
				failures += 1
				continue
			var scene := packed.instantiate()
			var surfaces := []
			for mesh: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
				if not mesh.mesh:
					continue
				for index in mesh.mesh.get_surface_count():
					surfaces.append(_surface(mesh, index))
			var clips := []
			for player: AnimationPlayer in scene.find_children("*", "AnimationPlayer", true, false):
				for clip in player.get_animation_list():
					clips.append(clip)
			print("CLIPS ", JSON.stringify([file, clips]))
			print("AUDIT ", JSON.stringify([file, surfaces]))
			models += 1
			scene.free()
	print("Models: %d, failed loads: %d" % [models, failures])
	quit(1 if failures or not models else 0)


func _surface(mesh: MeshInstance3D, index: int) -> Dictionary:
	var material := mesh.get_active_material(index)
	var source := mesh.mesh.surface_get_material(index)
	var row := {
		"mesh": mesh.name,
		"name": source.resource_name if source else "",
		"path": material.resource_path if material else "",
		"vertices": mesh.mesh.surface_get_array_len(index),
		"indices": mesh.mesh.surface_get_array_index_len(index),
	}
	if material is ShaderMaterial and material.shader:
		row.shader = material.shader.resource_path
		for parameter in SAMPLERS:
			var texture = material.get_shader_parameter(parameter)
			if texture is Texture2D:
				row[parameter] = texture.resource_path
				if parameter != &"base_texture":
					var toggle := "use_" + String(parameter)
					row[toggle] = material.get_shader_parameter(toggle)
		if row.shader.ends_with("/player_darkness.gdshader"):
			var axes: Vector4 = material.get_shader_parameter("mat_param1")
			row.axes = [axes.z, axes.w]
			row.tar_variant = material.get_shader_parameter("tar_variant")
			row.flow = material.get_shader_parameter("tar_flow_speed")
	elif material is StandardMaterial3D:
		row.transparency = material.transparency
		if material.albedo_texture:
			row.base_texture = material.albedo_texture.resource_path
		if material.normal_enabled and material.normal_texture:
			row.normal_texture = material.normal_texture.resource_path
	return row
