extends SceneTree
## Run against an imported CHR300 project with the animation lab installed.

func _initialize() -> void:
	var lab = load("res://animation_lab/animation_lab.tscn").instantiate()
	lab.initial_character = "chr300"
	root.add_child(lab)
	await process_frame
	var rig: Skeleton3D = lab.skeleton
	var mesh: MeshInstance3D = lab.model.find_children("*", "MeshInstance3D", true, false)[0]
	var material := mesh.get_active_material(0) as ShaderMaterial
	if not material or not material.get_shader_parameter("tar_model_space"):
		push_error("Missing CHR300 model-space tar material")
		quit(1)
		return
	if not lab.tentacles or not lab.tentacles.active or not material.shader.resource_path.ends_with("/chr300_tar.gdshader") or not material.get_shader_parameter("use_tar_normal_texture"):
		push_error("Missing CHR300 motion provenance, scene lighting or wave texture")
		quit(1)
		return
	var eye := rig.get_node_or_null("HelmetSocket/EyeFlare") as MeshInstance3D
	if not eye or not eye.get_active_material(0).get_shader_parameter("layers"):
		push_error("Missing CHR300 eye effect")
		quit(1)
		return
	# Left is +X on the imported rig, toward the tentacles.
	var helmet := rig.find_bone("bone_220")
	if helmet < 0 or eye.get_parent().bone_name != "bone_220":
		push_error("Missing CHR300 helmet attachment")
		quit(1)
		return
	var socket := rig.get_bone_global_rest(helmet) * eye.position
	if socket.distance_to(Vector3(0.048, 1.994, 0.182)) > 0.006:
		push_error("Eye flare must sit over the left socket")
		quit(1)
		return
	for id in [2, 230, 64, 66, 110]:
		var source := rig.get_node_or_null("TarSource%d" % id) as BoneAttachment3D
		if not source or source.bone_name != "bone_%03d" % id:
			push_error("Missing CHR300 drip attachment on bone %d" % id)
			quit(1)
			return
		var drip := source.get_node("TarDrips") as GPUParticles3D
		var strands := drip.draw_pass_1.surface_get_material(0) as ShaderMaterial if drip else null
		if not strands or not strands.get_shader_parameter("strand") or not drip.process_material:
			push_error("Missing CHR300 strand textures")
			quit(1)
			return
	var modifier = lab.tentacles
	if not is_equal_approx(modifier.flow_rate, 0.6) or material.get_shader_parameter("tar_flow_speed") != 0.0:
		push_error("Expected one CHR300 wave clock at 0.6 cycles per second")
		quit(1)
		return
	modifier.set_tar_phase(0.25)
	var offset_uv: Vector4 = mesh.get_instance_shader_parameter("tar_uv_offset")
	if not offset_uv.is_equal_approx(Vector4(0, 0, 0, 0.25)):
		push_error("Positive V must move the projected normal downward")
		quit(1)
		return
	if modifier.helpers.size() != 15 or modifier.chains.size() != 4:
		push_error("Missing decoded CHR300 controls")
		quit(1)
		return
	if DisplayServer.get_name() != "headless" and OS.get_cmdline_user_args().size() == 1:
		lab.get_node("UI").hide()
		lab.ground.hide()
		lab.yaw = -0.65
		lab.distance = 3.2
		for frame in 30:
			await process_frame
		await RenderingServer.frame_post_draw
		var capture := root.get_texture().get_image()
		capture.save_png(OS.get_cmdline_user_args()[0])
	# Isolate the wave measurements from the independent VFX clocks.
	eye.hide()
	for drip in rig.find_children("TarDrips", "GPUParticles3D", true, false):
		drip.hide()
	lab.paused = true
	lab._apply_speed()
	for frame in 6:
		await process_frame
	var phase: float = modifier.chains[0].phase
	var uv: float = modifier.phase_uv
	lab._seek(0.25)
	lab._restart()
	if modifier.chains[0].phase != phase or modifier.phase_uv != uv:
		push_error("Seeking or restarting reset the wave clock")
		quit(1)
		return
	lab.player.active = false
	rig.reset_bone_poses()
	modifier.reset_motion()
	await process_frame
	await process_frame
	var rest := PackedVector3Array()
	for chain in modifier.chains:
		rest.append(chain.displaced[-1])
	# Step the solver against a frozen rig to isolate the wave from animation.
	for frame in 30:
		await process_frame
	var min_motion := INF
	var ticks: int = modifier.updates
	for i in 4:
		var chain = modifier.chains[i]
		var tip: Vector3 = chain.displaced[-1]
		min_motion = minf(min_motion, tip.distance_to(rest[i]))
		if chain.displaced.size() != (7 if i == 0 else 6):
			quit(1)
			return
	await process_frame
	await process_frame
	print("Minimum tip motion (m): ", min_motion, " ticks: ", ticks)
	if modifier.updates <= ticks:
		quit(1)
		return
	# At 60 fps the fixed seed moves all four tips by at least 6.3 cm
	# after 15 ticks. Without wave feedback the slowest moves under 1 cm.
	if min_motion < (0.05 if ticks == 15 else 0.001):
		quit(1)
		return
	modifier.flow_rate = 0.0
	modifier.set_tar_phase(0.0)
	if DisplayServer.get_name() != "headless":
		lab.set_process(false)
		rig.reset_bone_poses()
		lab.camera.position = Vector3(0, 1, 4)
		lab.camera.look_at(Vector3.UP)
		lab.get_node("UI").hide()
		lab.ground.hide()
		material.set_shader_parameter("tar_flow_speed", 0.0)
		await process_frame
		await RenderingServer.frame_post_draw
		var bent := root.get_texture().get_image()
		lab.tentacle_toggle.button_pressed = false
		modifier.set_tar_phase(0.0)
		await process_frame
		await process_frame
		await RenderingServer.frame_post_draw
		var still := root.get_texture().get_image()
		var bending := _difference(bent, still)
		print("Mean RGB difference from secondary motion: ", bending)
		modifier.set_tar_phase(0.1)
		await process_frame
		await RenderingServer.frame_post_draw
		var flow := _difference(still, root.get_texture().get_image())
		print("Mean RGB difference after 0.1 UV cycle: ", flow)
		modifier.set_tar_phase(0.0)
		var stable := await _compare(lab, material, true)
		var baseline := await _compare(lab, material, false)
		material.set_shader_parameter("tar_model_space", true)
		print("Mean RGB difference, local vs world: ", stable, " / ", baseline)
		if bending <= stable * 5.0 or flow <= stable * 10.0 or baseline <= 0.0 or stable >= baseline * 0.1:
			quit(1)
			return
	lab.tentacle_toggle.button_pressed = false
	var bone := rig.find_bone("bone_000")
	var offset := Vector3(3, 1, -2)
	var rotation := Quaternion(Vector3.UP, 0.7)
	rig.set_bone_pose_position(bone, offset)
	rig.set_bone_pose_rotation(bone, rotation)
	await process_frame
	await process_frame
	var origin: Vector3 = mesh.get_instance_shader_parameter("tar_root_local")
	var q: Vector4 = mesh.get_instance_shader_parameter("tar_inverse_rotation")
	var point := Vector3(0.4, 0.2, 0.1)
	var recovered := Quaternion(q.x, q.y, q.z, q.w) * (rotation * point + offset - origin)
	print("CHR300 root compensation error: ", recovered.distance_to(point))
	quit(0 if recovered.is_equal_approx(point) else 1)


func _compare(lab: Node, material: ShaderMaterial, local: bool) -> float:
	material.set_shader_parameter("tar_model_space", local)
	var shift := Vector3(0.25, 0.125, 0.125)
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	var before := root.get_texture().get_image()
	lab.model_root.position += shift
	lab.camera.position += shift
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	var after := root.get_texture().get_image()
	lab.model_root.position -= shift
	lab.camera.position -= shift
	return _difference(before, after)


func _difference(before: Image, after: Image) -> float:
	var difference := 0.0
	for y in before.get_height():
		for x in before.get_width():
			var delta := before.get_pixel(x, y) - after.get_pixel(x, y)
			difference += absf(delta.r) + absf(delta.g) + absf(delta.b)
	return difference / (3 * before.get_width() * before.get_height())
