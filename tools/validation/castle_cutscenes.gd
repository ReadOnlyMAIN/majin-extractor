extends SceneTree
## Run headless against the installed castle. Exercise real queues and both input types.

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var castle := (load("res://castle_opening.tscn") as PackedScene).instantiate()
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
		var steps: int = solver.simulation_steps
		await process_frame
		await process_frame
		assert(solver.simulation_steps > steps)
		print("Physics groups ", solver.groups.size(), ", obstacles ", solver.obstacles.size())
		var shots := player.get_animation_list()
		assert(shots.size() == [11, 8, 33][index])
		for shot in shots:
			assert(player.current_animation == shot)
			player.advance(player.current_animation_length * 0.5)
			await process_frame
			await process_frame
			assert(solver.last_clip == shot)
			for group in solver.groups:
				for point in group.points:
					assert(point.is_finite())
			if shot != shots[-1] or index == 2:
				player.advance(player.current_animation_length * 0.5 + 0.001)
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
		assert(hero.get_node("HUD").visible and root.get_camera_3d() == hero.get_node("ThirdPersonCamera"))
		assert(not manager._audio._demo.playing)
		for loop in manager._audio._level:
			assert(loop.playing and loop.stream.loop and not loop.stream_paused)
		print("Passed scene ", index, " with ", shots.size(), " shots")
	castle.queue_free()
	await create_timer(0.35).timeout
	quit()
