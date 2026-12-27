extends SceneTree
## Validate the saved castle instance and sample the baked SQB tracks.

func _initialize() -> void:
	quit(1)  # Keep a failed assertion from leaving a headless process running.
	var castle := (load("res://castle_opening.tscn") as PackedScene).instantiate()
	var effects := castle.get_node("Map513/MapEffects")
	var total := 0
	var layers := 0
	for effect in effects.get_children():
		for layer in effect.get_children():
			layers += 1
			total += layer.multimesh.instance_count
			assert(layer.multimesh.mesh and layer.material_override.get_shader_parameter("atlas"))
			assert(layer.multimesh.get_instance_transform(0).basis == Basis.IDENTITY)
	assert(effects.get_child_count() == 12 and layers == 174 and total == 925)
	var flame := effects.get_node("Effect1782/Layer7") as MultiMeshInstance3D
	var material := flame.material_override as ShaderMaterial
	var row: int = material.get_shader_parameter("row")
	var tracks: Texture2D = material.get_shader_parameter("tracks")
	var sample := tracks.get_image().get_pixel(12, row * 4 + 1)
	print("Sample ", sample, " row ", row, " format ", tracks.get_image().get_format())
	assert(sample.r == 2.6875 and sample.g == 4.25 and sample.a == 0.351806640625)
	print(effects.get_child_count(), " effects, ", layers, " layers, ", total, " instances")
	castle.free()
	quit(0)
