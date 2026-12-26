extends SceneTree
## Check the imported animation and both body rigs at the source sample rate.


func _initialize() -> void:
	_validate.call_deferred()


func _validate() -> void:
	var model := (load("res://original_files/decoded/chara/chr1.tscn") as PackedScene).instantiate()
	root.add_child(model)
	model.get_animation_tree().active = false
	var player: AnimationPlayer = model.get_animation_player()
	var rig: Skeleton3D = model._skeleton
	var brow := rig.find_bone("bone_125")
	var lid := rig.find_bone("bone_161")
	var checked := 0
	for cinematic in [false, true]:
		model.cinematic_render = cinematic
		var body: Skeleton3D = model._find_skeleton(model._pieces["body"])
		var upper := body.find_bone("bone_157" if cinematic else "bone_161")
		var lower := body.find_bone("bone_161")
		for clip in player.get_animation_list():
			if not clip.begins_with("c100_0060_"):
				continue
			player.play(clip)
			for frame in range(roundi(player.current_animation_length * 30.0) + 1):
				player.seek(frame / 30.0, true)
				model._sync_poses()
				var displacement := rig.get_bone_pose_position(lid) - rig.get_bone_rest(lid).origin
				var actual := body.get_bone_pose_position(upper) - body.get_bone_rest(upper).origin
				if displacement.distance_to(actual) > 0.00001 or (cinematic and
						body.get_bone_pose_position(lower).distance_to(body.get_bone_rest(lower).origin) > 0.00001):
					push_error("Lid transfer failed in %s at frame %d" % [clip, frame])
					quit(1)
					return
				if not clip.contains("tired") and absf(rig.get_bone_pose_position(brow).z - 0.04712389) > 0.00001:
					push_error("Unexpected brow translation in %s at frame %d" % [clip, frame])
					quit(1)
					return
			checked += 1
	print("Checked %d chr1 clip/body pairs" % checked)
	quit(0 if checked == 16 else 1)
