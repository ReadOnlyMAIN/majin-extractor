extends SceneTree
## Exercise the imported scenes without relying on the lab UI.

func _initialize() -> void:
	_validate.call_deferred()


func _validate() -> void:
	for path in OS.get_cmdline_user_args():
		var packed := load(path) as PackedScene
		if not packed:
			quit(1)
			return
		var scene := packed.instantiate()
		root.add_child(scene)
		var modifier = scene.find_child("ModTentacle", true, false)
		if not modifier or not modifier.active or modifier.chains.is_empty():
			push_error("Missing ModTentacle on " + path)
			quit(1)
			return
		var report: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path.get_basename() + ".motion.json"))
		if modifier.parameters != report.mod_tentacle or modifier.operations != report.secondary_motion.operations:
			push_error("Stale secondary motion data on " + path)
			quit(1)
			return
		var player: AnimationPlayer = modifier.player
		var clip := ""
		for name in player.get_animation_list():
			if modifier.clips.has(name) and player.get_animation(name).length > 0.6:
				clip = name
				if "idle" in name.to_lower():
					break
		if clip.is_empty():
			push_error("No playable clip on " + path)
			quit(1)
			return
		var explicit := []
		for segment in report.segments:
			if segment.name == clip:
				for ids in segment.explicit_bone_ids.values():
					explicit.append_array(ids)
				break
		player.play(clip)
		for frame in 20:
			await process_frame
		var moving := 0
		for chain in modifier.chains:
			var authored := false
			for id in chain.data.bone_ids.slice(1):
				if id in explicit:
					authored = true
			if chain.displaced.is_empty() != authored:
				push_error("Incorrect track selection for piece %s in %s" % [chain.data.index, path])
				quit(1)
				return
			if authored:
				continue
			if not chain.displaced[-1].is_finite():
				push_error("Invalid tip in " + path)
				quit(1)
				return
			moving += 1
		print(path, " ", clip, " chains ", moving, "/", modifier.chains.size(),
				" helpers ", modifier.helpers.size(), " ticks ", modifier.updates, " tar meshes ", modifier.tar_meshes.size())
		if moving == 0 or modifier.updates == 0 or (path.ends_with("chr300.glb") and (
				modifier.helpers.size() != 15 or moving != 4 or modifier.tar_meshes.is_empty())):
			quit(1)
			return
		player.speed_scale = 0.0
		var position := player.current_animation_position
		var phase: float = modifier.phase_uv
		var ticks: int = modifier.updates
		await process_frame
		await process_frame
		if player.current_animation_position != position or modifier.updates <= ticks or (
				modifier.flow_rate != 0.0 and modifier.phase_uv == phase):
			push_error("Expected a frozen clip with active secondary motion on " + path)
			quit(1)
			return
		modifier.fast = true
		player.speed_scale = 1.0
		for frame in 2:
			await process_frame
		var expected := move_toward(modifier.parameters.speed_factors[0],
				modifier.parameters.speed_factors[1], modifier.parameters.speed_step)
		if not is_equal_approx(modifier.speed_factor, expected):
			push_error("Incorrect speed transition on " + path)
			quit(1)
			return
		scene.free()
	quit()
