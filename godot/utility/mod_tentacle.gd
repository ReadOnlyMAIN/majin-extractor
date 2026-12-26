extends SkeletonModifier3D
## PS3 secondary motion. The importer embeds the decoded data in the scene.

@export_storage var parameters: Dictionary
@export_storage var operations: Array
@export_storage var clips: Dictionary
@export_storage var unit_scale: float
@export_storage var frame_rate: float
@export var fast := false
@export var phase_seed := 0
var enabled := true
var controls_enabled := true
## UV cycles per second. A negative rate selects the constructor default.
@export var flow_rate := -1.0
var tar_meshes: Array[MeshInstance3D] = []
var chains: Array[Chain] = []
var helpers: Array[Dictionary] = []
var player: AnimationPlayer
var clip := ""
var root_bone := -1
var opposite_shoulder := -1
var remainder := 0.0
var speed_factor := 0.0
var updates := 0
var phase_uv := 0.0


class Chain:
	var data: Dictionary
	var bones := PackedInt32Array()
	var lengths := PackedFloat32Array()
	var displaced := PackedVector3Array()
	var phase: float
	var roll: float


func _ready() -> void:
	var rig := get_skeleton()
	var scene := owner
	if not rig or not scene or parameters.is_empty():
		active = false
		return
	var players := scene.find_children("*", "AnimationPlayer", true, false)
	if players.size():
		player = players[0]
	for piece in parameters.pieces:
		var chain := Chain.new()
		chain.data = piece
		for id in piece.bone_ids:
			var bone := rig.find_bone("bone_%03d" % int(id))
			if bone < 0 or (not chain.bones.is_empty() and rig.get_bone_parent(bone) != chain.bones[-1]):
				push_error("ModTentacle skeleton mismatch on piece %d" % piece.index)
				active = false
				return
			chain.bones.append(bone)
		chains.append(chain)
	for op in operations:
		if op.source_ids.size() != 1 or int(op.opcode) not in [0, 1, 7]:
			continue
		var target := rig.find_bone("bone_%03d" % int(op.target_id))
		var source := rig.find_bone("bone_%03d" % int(op.source_ids[0]))
		if target >= 0 and source >= 0:
			helpers.append({"target": target, "source": source, "gain": op.gain,
				"opcode": int(op.opcode), "id": int(op.target_id)})
	if flow_rate < 0.0:
		flow_rate = parameters.tar_constants.flow_rate.value
	root_bone = rig.find_bone("bone_000")
	for mesh in scene.find_children("*", "MeshInstance3D", true, false):
		if mesh.get_node_or_null(mesh.skeleton) != rig:
			continue
		for surface in mesh.mesh.get_surface_count():
			var material := mesh.get_active_material(surface) as ShaderMaterial
			if material and material.get_shader_parameter("tar_model_space") == true:
				tar_meshes.append(mesh)
				break
	if root_bone >= 0 and not tar_meshes.is_empty():
		rig.skeleton_updated.connect(_update_tar_root)
	reset_motion()


func _update_tar_root() -> void:
	var pose := get_skeleton().get_bone_global_pose(root_bone)
	var q := pose.basis.orthonormalized().get_rotation_quaternion().inverse()
	for mesh in tar_meshes:
		mesh.set_instance_shader_parameter(&"tar_root_local", pose.origin)
		mesh.set_instance_shader_parameter(&"tar_inverse_rotation", Vector4(q.x, q.y, q.z, q.w))


func set_tar_phase(value: float) -> void:
	phase_uv = fposmod(value, 1.0)
	var angle := deg_to_rad(parameters.tar_constants.flow_angle_degrees.value)
	var uv := Vector2.from_angle(angle) * phase_uv
	for mesh in tar_meshes:
		mesh.set_instance_shader_parameter(&"tar_uv_offset", Vector4(0, 0, uv.x, uv.y))


func reset_pose_history() -> void:
	# A pose jump invalidates interpolated positions, but not the wave clock.
	for chain in chains:
		chain.displaced.clear()
		chain.lengths.clear()


func reset_motion() -> void:
	var random := RandomNumberGenerator.new()
	random.seed = phase_seed
	set_tar_phase(0.0)
	speed_factor = parameters.speed_factors[int(fast)]
	updates = 0
	remainder = 0.0
	reset_pose_history()
	for chain in chains:
		chain.phase = random.randi() % int(parameters.phase_modulus_deg) if parameters.randomize_phases else 0
		chain.roll = random.randi() % int(parameters.phase_modulus_deg) if parameters.randomize_phases else 0


func _apply_helpers(rig: Skeleton3D, blocked: Array) -> void:
	for op in helpers:
		if op.id in blocked:
			continue
		var rest := rig.get_bone_rest(op.source).basis.get_rotation_quaternion()
		var current := rig.get_bone_pose_rotation(op.source)
		var relative := rest.inverse() * current
		var rotation: Quaternion
		match op.opcode:
			0:
				rotation = Quaternion.IDENTITY.slerp(relative, op.gain)
			1:
				rotation = Quaternion(Vector3.RIGHT, relative.get_euler(EULER_ORDER_ZYX).x * op.gain)
			7:
				var angle := current.get_euler(EULER_ORDER_ZYX).z - rest.get_euler(EULER_ORDER_ZYX).z
				rotation = Quaternion(Vector3.BACK, wrapf(angle, -PI, PI) * op.gain)
		var reference := rig.get_bone_rest(op.target).basis.get_rotation_quaternion()
		rig.set_bone_pose_rotation(op.target, reference * rotation)


func _process_modification_with_delta(delta: float) -> void:
	# Skeleton time continues when playback is paused or its speed changes.
	if delta > 0.0 and flow_rate != 0.0:
		set_tar_phase(phase_uv + delta * flow_rate)
	if not player or not clips.has(player.assigned_animation):
		return
	if clip != player.assigned_animation:
		clip = player.assigned_animation
		reset_pose_history()
	var rig := get_skeleton()
	var blocked: Array = clips[clip]
	if controls_enabled:
		_apply_helpers(rig, blocked)
	if not enabled:
		return
	remainder += delta * frame_rate
	var steps := int(remainder)
	remainder -= steps
	var advances := PackedFloat32Array()
	for tick in steps:
		speed_factor = move_toward(speed_factor, parameters.speed_factors[int(fast)], parameters.speed_step)
		advances.append(speed_factor)
	for chain in chains:
		if -1 - int(chain.data.index) in blocked:
			continue
		_update_chain(rig, chain, advances)
	updates += steps


func _update_chain(rig: Skeleton3D, chain: Chain, advances: PackedFloat32Array) -> void:
	var piece := chain.data
	var poses: Array[Transform3D] = []
	var targets := PackedVector3Array()
	for bone in chain.bones:
		var pose := rig.get_bone_global_pose(bone)
		poses.append(pose)
		targets.append(pose.origin)
	if piece.virtual_tip:
		targets.append(targets[-1] + poses[-1].basis.x.normalized() * targets[-1].distance_to(targets[-2]))
	var initialize := chain.displaced.is_empty()
	if initialize:
		chain.displaced = targets.duplicate()
		chain.lengths.resize(targets.size())
	if initialize or updates < parameters.length_refresh_updates:
		for i in range(1, targets.size()):
			chain.lengths[i] = targets[i].distance_to(targets[i - 1])
	for advance in advances:
		# 0x4ef5f4 saves the previous wave-displaced position. Clamp the
		# entire interpolated chain before adding this tick's wave in place.
		for i in targets.size():
			var point := chain.displaced[i].lerp(targets[i], parameters.position_weights[i])
			if i > 0:
				var offset := point - chain.displaced[i - 1]
				var length := chain.lengths[i]
				var limit := length * length + float(parameters.length_squared_slack) * unit_scale * unit_scale
				if i == poses.size() or offset.length_squared() > limit:
					point = chain.displaced[i - 1] + offset.normalized() * length
			chain.displaced[i] = point
		var local_y := Vector3.UP.rotated(Vector3.RIGHT, deg_to_rad(chain.roll))
		var wave := Vector3.ZERO
		for i in targets.size():
			var amplitude: float = unit_scale * (float(piece.amplitude_cm) + i * piece.amplitude_step_cm)
			var direction := poses[mini(i, poses.size() - 1)].basis.orthonormalized() * local_y
			wave += direction * amplitude * sin(deg_to_rad(chain.phase + i * piece.phase_step_deg))
			chain.displaced[i] += wave
		chain.phase = fposmod(chain.phase + advance * piece.phase_rate_deg, 360.0)
		chain.roll = fposmod(chain.roll + advance * piece.twist_rate_deg, 360.0)
	var points := chain.displaced
	if opposite_shoulder >= 0 and piece.virtual_tip:
		# Keep the main arm outside the torso in castle shots. Rotate only the
		# rendered points so the wave retains its history and segment lengths.
		var shoulder := rig.get_bone_parent(chain.bones[0])
		var side := (rig.get_bone_global_pose(shoulder).origin - rig.get_bone_global_pose(opposite_shoulder).origin).normalized()
		var direction := (points[poses.size() - 1] - points[0]).normalized()
		var tangent := direction.slide(side)
		if direction.dot(side) < 0.0 and not tangent.is_zero_approx():
			var swing := Quaternion(direction, tangent.normalized())
			points = points.duplicate()
			for i in range(1, points.size()):
				points[i] = points[0] + swing * (points[i] - points[0])
	for i in poses.size():
		var pose := poses[i]
		pose.origin = points[i]
		if i + 1 == targets.size():
			pose.basis = poses[i - 1].basis
		else:
			var axis := points[i + 1] - pose.origin
			if not axis.is_zero_approx():
				pose.basis = Basis(Quaternion(pose.basis.x.normalized(), axis.normalized())) * pose.basis
		poses[i] = pose
		rig.set_bone_global_pose(chain.bones[i], pose)
