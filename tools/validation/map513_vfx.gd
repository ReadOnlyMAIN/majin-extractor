extends SceneTree
## Validate the saved castle instance and sample the baked SQB tracks.

func _initialize() -> void:
	quit(1)  # Keep a failed assertion from leaving a headless process running.
	var castle := (load("res://levels/castle_opening/castle_opening.tscn") as PackedScene).instantiate()
	var effects := castle.get_node("Map513/MapEffects")
	var total := 0
	var layers := 0
	for effect in effects.get_children().filter(func(child: Node) -> bool: return child is not Area3D):
		for layer in effect.get_children():
			layers += 1
			assert(layer.material_override.get_shader_parameter("atlas"))
			# The box follows the particles, around or next to the node origin.
			if layer is GPUParticles3D:
				total += layer.amount
				assert(layer.draw_pass_1 and layer.process_material and layer.visibility_aabb.has_volume())
				assert(not layer.local_coords)
			else:
				total += 1
				assert(layer is MeshInstance3D and layer.mesh and layer.custom_aabb.has_volume())
	assert(effects.get_child_count() == 12 and layers == 173 and total == 821)
	var glints := castle.get_node("Player/PlayerEffects/Effect1542Layer3") as GPUParticles3D
	assert(not glints.local_coords and glints.amount == 10 and glints.process_material)
	var water := effects.get_node("Water") as Area3D
	assert(water.triangles.size() == 6 and water.splashes.can_instantiate())
	var flame := effects.get_node("Effect1782/Layer7") as GPUParticles3D
	var material := flame.material_override as ShaderMaterial
	var row: int = material.get_shader_parameter("row")
	var tracks: Texture2D = material.get_shader_parameter("tracks")
	var image := tracks.get_image()
	var scale := image.get_pixel(12, row * 6 + 1)
	var angle := image.get_pixel(12, row * 6 + 2)
	print("Sample ", scale, angle, " row ", row, " format ", image.get_format())
	assert(scale.r == 2.6875 and scale.g == 4.25)
	assert(is_equal_approx(angle.b, 0.351806640625))
	# The torch emitter forward axis points up.
	assert(flame.basis.z.is_equal_approx(Vector3.UP))
	print(effects.get_child_count() - 1, " effects, ", layers, " layers, ", total, " instances")
	castle.free()
	quit(0)
