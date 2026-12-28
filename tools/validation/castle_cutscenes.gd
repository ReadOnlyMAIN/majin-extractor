extends SceneTree
## Run headless against the installed castle. Exercise shot timing and both input types.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var castle := (load("res://levels/castle_opening/castle_opening.tscn") as PackedScene).instantiate()
	root.add_child(castle)
	await process_frame
	var manager = castle.get_node("Cutscenes")
	var hero := castle.get_node("Player") as CharacterBody3D
	var gameplay = hero.get_node("chr1/AnimationRig/Skeleton3D/PS3SoftBody")
	for index in 3:
		if index > 0:
			hero.position = manager._map.to_global(manager.ENTRANCES[index])
			await physics_frame
			await process_frame
		var director = manager._map.get_child(-1)
		assert(director.get_node("Actor0").scene_file_path.ends_with("/chr101.glb"))
		assert(manager._audio._demo.playing and not manager._audio._demo.stream.loop)
		for loop in manager._audio._level:
			assert(not loop.playing or loop.stream_paused)
		assert(not hero.visible and not hero.get_node("HUD").visible)
		assert(root.get_camera_3d() == director._camera)
		var player: AnimationPlayer = director._animation
		var rig := director.get_node("Actor0/Skeleton3D") as Skeleton3D
		var solver = rig.get_node("PS3SoftBody")
		assert(solver.active and solver.player == player)
		assert(solver.get_script() == gameplay.get_script() and solver.profile == gameplay.profile)
		assert(solver.groups.size() == gameplay.groups.size() and not solver.groups.is_empty())
		assert(solver.obstacles.size() == gameplay.obstacles.size())
		for i in solver.obstacles.size():
			var obstacle = solver.obstacles[i]
			assert(obstacle.bone_a >= 0)
			assert(obstacle.bone_b >= 0 or solver.profile.collisions[i].kind == 1)
		for modifier in rig.get_children():
			if modifier is SkeletonModifier3D and modifier != solver:
				assert(not modifier.active)
		assert(director._ends[-1] == [1297, 875, 2055][index])
		assert(absf(director._ends[-1] / 30.0 - manager._audio._demo.stream.get_length()) < 0.04)
		var weapon := rig.get_node("RightGrip").get_child(0) as Node3D
		assert(weapon.scene_file_path.ends_with("/chr980.glb"))
		var guards: int = [0, 2, 3][index]
		var extras: Array = [["gim649"], [], ["gim535", "gim649"]][index]
		for i in extras.size():
			var extra: Node = director.get_node("Actor%d" % (guards + 1 + i))
			assert(extra.scene_file_path.ends_with("/%s.glb" % extras[i]))
		for i in guards:
			var guard := director.get_node("Actor%d/Skeleton3D" % (i + 1)) as Skeleton3D
			assert(guard.get_node("RightGrip").get_child(0).scene_file_path.ends_with("/chr910.glb"))
			var tentacles = guard.get_node("ModTentacle")
			var updates: int = tentacles.updates
			await create_timer(0.06).timeout
			assert(tentacles.updates > updates and not tentacles.chains[0].displaced.is_empty())
		var steps: int = solver.simulation_steps
		await process_frame
		await process_frame
		assert(solver.simulation_steps > steps)
		print("Physics groups ", solver.groups.size(), ", obstacles ", solver.obstacles.size())
		# Repeated audio samples must hold both simulations at the same pose.
		director.set_process(false)
		await process_frame
		steps = solver.simulation_steps
		var wave = director.get_node_or_null("Actor1/Skeleton3D/ModTentacle")
		var ticks: int = wave.updates if wave else 0
		for repeat in 4:
			director._present(director.elapsed)
			await process_frame
		assert(solver.simulation_steps == steps)
		if wave:
			assert(wave.updates == ticks)
		director._present(director.elapsed + 0.1)
		await process_frame
		assert(solver.simulation_steps > steps)
		if wave:
			assert(wave.updates == ticks + 3)
		director.set_process(true)
		var shots := player.get_animation_list()
		assert(shots.size() == [11, 8, 33][index])
		# A stalled render frame must catch up to the mix without accumulating cut delays.
		manager._audio._demo.seek(1.0)
		await create_timer(0.1).timeout
		assert(absf(director.elapsed - manager._audio._demo.get_playback_position() + director._latency) < 0.1)
		var start := 0
		for shot in shots:
			var end: int = director._ends[int(shot)]
			if index == 2 and int(shot) == 18:
				assert(start == 935)
				director._present(934.99 / 30.0)
				assert(weapon.get_parent().bone_name == "bone_250")
				director._present(935.0 / 30.0)
				await process_frame
				await process_frame
				var hand := rig.global_transform * rig.get_bone_global_pose(rig.find_bone("bone_250"))
				assert(weapon.global_position.distance_to(hand.origin) < 0.001)
				assert(weapon.global_basis.get_rotation_quaternion().angle_to(hand.basis.get_rotation_quaternion()) < 0.002)
			director._present((start + end) / 60.0)
			if index == 2:
				assert(weapon.get_parent().bone_name == ("bone_250" if start < 935 else "bone_002"))
				if start >= 935:
					assert(weapon.get_parent().get_parent() == director.get_node("Actor1/Skeleton3D"))
			start = end
			assert(player.current_animation == shot)
			await process_frame
			await process_frame
			assert(solver.last_clip == shot)
			for group in solver.groups:
				for point in group.points:
					assert(point.is_finite())
		if index == 2:
			director._present(start / 30.0)
		if index < 2:
			var key := InputEventKey.new()
			key.keycode = KEY_ESCAPE
			var button := InputEventJoypadButton.new()
			button.button_index = JOY_BUTTON_B
			var event: InputEvent = key if index == 0 else button
			event.set("pressed", true)
			director._input(event)
			director._process(0.6)
			event.set("pressed", false)
			director._input(event)
			assert(director._held == 0 and not hero.visible)
			event.set("pressed", true)
			director._input(event)
			director._process(1.01)
		await process_frame
		assert(manager._next == index + 1 and hero.visible and hero.can_process())
		var grip = hero.get_node("RightGrip")
		assert(grip.get_child(0).is_visible_in_tree() and grip.bone_idx >= 0)
		await process_frame
		var master := gameplay.get_parent() as Skeleton3D
		var pose := master.global_transform * master.get_bone_global_pose(master.find_bone("bone_250"))
		assert(grip.global_position.distance_to(pose.origin) < 0.001)
		assert(grip.get_child(0).scene_file_path.ends_with("/chr980.glb"))
		assert(hero.get_node("HUD").visible and root.get_camera_3d() == hero.get_node("ThirdPersonCamera"))
		assert(not manager._audio._demo.playing)
		for loop in manager._audio._level:
			assert(loop.playing and loop.stream.loop and not loop.stream_paused)
		print("Passed scene ", index, " with ", shots.size(), " shots")
	castle.queue_free()
	await create_timer(0.35).timeout
	quit()
