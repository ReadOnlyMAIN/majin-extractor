extends SceneTree
## Validate the actual equipped body, including transfer from the hidden master.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var model = load("res://original_files/decoded/chara/chr1.tscn").instantiate()
	root.add_child(model)
	await process_frame
	var solver = model._softbody
	if not solver or solver.groups.size() != 9 or solver.obstacles.size() != 18:
		push_error("Missing CHR1 SSR groups or CSR colliders")
		quit(1)
		return
	var player: AnimationPlayer = model.get_animation_player()
	var cape = solver.groups[-1]
	var max_stretch := 0.0
	for cinematic in [model.cinematic_render, not model.cinematic_render]:
		if model.cinematic_render != cinematic:
			model.cinematic_render = cinematic
		var piece: Node = model._pieces.body
		var rig: Skeleton3D = model._find_skeleton(piece)
		for modifier in piece.find_children("*", "SkeletonModifier3D", true, false):
			if modifier.name.begins_with("Majin") and modifier.active:
				push_error("Duplicate physical modifier on equipped body")
				quit(1)
				return
		var bone := rig.find_bone("bone_044")
		var root_id := rig.find_bone("bone_005")
		player.play("c100_0010_run_02_00")
		player.advance(0.0)
		var max_motion := 0.0
		var first := Vector3.ZERO
		for frame in 100:
			if not player.is_playing():
				player.play("c100_0010_run_02_00")
			await process_frame
			var tip := rig.get_bone_global_pose(bone).origin - rig.get_bone_global_pose(root_id).origin
			if frame == 0:
				first = tip
			max_motion = maxf(max_motion, tip.distance_to(first))
			for group in solver.groups:
				for i in group.points.size():
					if not group.points[i].is_finite():
						push_error("Non-finite cell")
						quit(1)
						return
					if i % group.rows != 0:
						var length: float = group.points[i].distance_to(group.points[i - 1])
						max_stretch = maxf(max_stretch, length / group.lengths[i] - 1.0)
		print("CHR1 ", piece.name, " tip travel (m) ", max_motion, " max extension ", max_stretch, " steps ", solver.simulation_steps)
		if max_motion < 0.001 or max_stretch > solver.profile.strain_threshold + 0.0001:
			quit(1)
			return
	player.speed_scale = 0.0
	await process_frame
	var frozen: PackedVector3Array = cape.points.duplicate()
	await process_frame
	await process_frame
	quit(0 if cape.points == frozen else 1)
