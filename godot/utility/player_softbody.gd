extends SkeletonModifier3D
## Integrate PS3 CHAIN and CLOTH cells on the original CHR100 animation rig.
## Positions, speeds, forces and obstacle dimensions use source centimetres.

var profile: Dictionary
var player: AnimationPlayer
var groups: Array[Group] = []
var obstacles: Array[Obstacle] = []
var last_clip := ""
var last_time := 0.0
var simulation_steps := 0


class Link:
	var a: int
	var b: int
	var length: float
	var stiffness: float


class Group:
	var data: Dictionary
	var rows: int
	var bones := PackedInt32Array()
	var links: Array[Link] = []
	var points := PackedVector3Array()
	var velocity := PackedVector3Array()
	var forces := PackedVector3Array()
	var lengths := PackedFloat32Array()
	var previous := PackedVector3Array()
	var remainder := 0.0

	func connect_cells(a: int, b: int, stiffness: float) -> void:
		var link := Link.new()
		link.a = a
		link.b = b
		link.stiffness = stiffness
		link.length = points[a].distance_to(points[b])
		if link.length > 0.0:
			links.append(link)


class Obstacle:
	var bone_a: int
	var bone_b: int
	var local_a: Vector3
	var local_b: Vector3
	var radius: float
	var end_radius: float
	var a: Vector3
	var axis: Vector3
	var inverse_length_squared: float


func _vector(values: Array) -> Vector3:
	return Vector3(values[0], values[1], values[2])


func _ready() -> void:
	var rig := get_skeleton()
	for record in profile.collisions:
		var obstacle := Obstacle.new()
		obstacle.bone_a = rig.find_bone("bone_%03d" % record.bone_a)
		obstacle.bone_b = rig.find_bone("bone_%03d" % record.bone_b) if record.kind != 1 else -1
		obstacle.local_a = _vector(record.point_a)
		obstacle.local_b = _vector(record.point_b)
		obstacle.radius = record.radius
		obstacle.end_radius = record.end_radius
		obstacles.append(obstacle)
	for data in profile.groups:
		if not data.simulation_enabled:
			continue
		var group := Group.new()
		group.data = data
		group.rows = int(data.rows)
		for column in data.columns:
			for id in column:
				var bone := rig.find_bone("bone_%03d" % id)
				if bone < 0:
					push_error("Missing SSR bone %d" % id)
					active = false
					return
				group.bones.append(bone)
			group.bones.append(-1)
		group.points = _targets(rig, group, true)
		group.velocity.resize(group.points.size())
		group.forces.resize(group.points.size())
		group.lengths.resize(group.points.size())
		for i in group.points.size():
			var row := i % group.rows
			if row > 0:
				group.lengths[i] = group.points[i].distance_to(group.points[i - 1])
				group.connect_cells(i - 1, i, data.kt)
			if row > 1:
				group.connect_cells(i - 2, i, data.kb)
			if i >= group.rows:
				group.connect_cells(i - group.rows, i, data.kt)
				if row > 0:
					group.connect_cells(i - group.rows - 1, i, data.ks)
					group.connect_cells(i - group.rows, i - 1, data.ks)
		groups.append(group)


func _targets(rig: Skeleton3D, group: Group, rest: bool) -> PackedVector3Array:
	var result := PackedVector3Array()
	var pose := Transform3D.IDENTITY
	for i in group.bones.size():
		var bone := group.bones[i]
		if bone >= 0:
			pose = rig.get_bone_global_rest(bone) if rest else rig.get_bone_global_pose(bone)
			pose = rig.global_transform * pose
			result.append(pose.origin / profile.scale)
		else:
			var tail := _vector(group.data.tails[i / group.rows])
			result.append(result[-1] + pose.basis * tail)
	return result


func _update_obstacles(rig: Skeleton3D) -> void:
	for obstacle in obstacles:
		var pose := rig.global_transform * rig.get_bone_global_pose(obstacle.bone_a)
		obstacle.a = pose.origin / profile.scale + pose.basis * obstacle.local_a
		if obstacle.bone_b < 0:
			continue
		pose = rig.global_transform * rig.get_bone_global_pose(obstacle.bone_b)
		obstacle.axis = pose.origin / profile.scale + pose.basis * obstacle.local_b - obstacle.a
		obstacle.inverse_length_squared = 1.0 / maxf(obstacle.axis.length_squared(), 0.000001)


func _process_modification_with_delta(delta: float) -> void:
	var rig := get_skeleton()
	var reset := false
	var looped := false
	var new_clip := false
	if player and player.assigned_animation != "":
		var time := player.current_animation_position
		delta *= absf(player.get_playing_speed())
		looped = last_clip == player.assigned_animation and time < last_time and player.current_animation_length - last_time + time <= delta * 2.0 + 0.001
		new_clip = last_clip != player.assigned_animation
		reset = new_clip or (not looped and absf(time - last_time) > delta + 0.001)
		last_time = time
		last_clip = player.assigned_animation
	_update_obstacles(rig)
	for group in groups:
		var targets := _targets(rig, group, false)
		var initialize := group.previous.is_empty() or new_clip
		if reset or initialize or delta > 0.25:
			group.points = targets.duplicate()
			group.previous = targets
			group.velocity.fill(Vector3.ZERO)
			group.remainder = 0.0
		elif looped:
			# Remove the root-motion discontinuity without losing the previous drape.
			var shift := Vector3.ZERO
			for i in targets.size():
				if i % group.rows == 0:
					shift = targets[i] - group.previous[i]
				group.points[i] += shift
			group.previous = targets
		var dt: float = group.data.update_delta
		group.remainder += delta
		var steps := int(group.remainder / dt)
		group.remainder -= steps * dt
		if initialize:
			steps = group.data.warmup_steps
		for step in steps:
			_step(group, targets, step, steps, dt)
		if steps > 0:
			group.previous = targets
			simulation_steps += steps
		_apply_pose(rig, group)


func _step(group: Group, targets: PackedVector3Array, step: int, steps: int, dt: float) -> void:
	var data := group.data
	var rows := group.rows
	var points := group.points
	var mass: float = data.cell_mass
	var gravity: float = profile.gravity_cm
	var movement := Vector3.ZERO
	for i in points.size():
		var row := i % rows
		group.forces[i] = Vector3.ZERO
		if row == 0:
			var anchor := group.previous[i].lerp(targets[i], float(step + 1) / steps)
			movement = anchor - points[i]
			points[i] = anchor
			continue
		# PPU 0xb93840 and 0xb85dc8 interpolate two percentages along free cells.
		var fraction := float(row - 1) / maxi(1, rows - 2)
		points[i] += movement * (lerpf(data.move_strength_raw[0], data.move_strength_raw[1], fraction) / profile.strength_divisor)
		var down := Vector3.DOWN
		if data.use_motion_gravity:
			down = (targets[i] - targets[i - 1]).normalized()
		var velocity := group.velocity[i]
		var drag: float = data.air_damping
		if points.size() > rows:
			var left := i - rows if i >= rows else i
			var right := i + rows if i + rows < points.size() else i
			var normal := (points[right] - points[left]).cross(points[i] - points[i - 1]).normalized()
			drag *= absf(velocity.normalized().dot(normal))
		group.forces[i] = down * gravity * mass - velocity * drag
	for link in group.links:
		var axis := points[link.b] - points[link.a]
		var length := axis.length()
		if length == 0:
			continue
		var strain := (length - link.length) / link.length
		var force := axis * (link.stiffness * strain / length)
		if strain < 0:
			force *= 0.5
		group.forces[link.a] += force
		group.forces[link.b] -= force
	var swing := Quaternion.IDENTITY
	for i in points.size():
		if i % rows == 0:
			swing = Quaternion.IDENTITY
			continue
		var start := points[i]
		group.velocity[i] += group.forces[i] * (dt / mass)
		var point := start + group.velocity[i] * dt
		var radius: float = data.radius[i] if data.use_additional_data else 0.0
		for id in data.collision_ids:
			var obstacle := obstacles[int(id)]
			var t := clampf((point - obstacle.a).dot(obstacle.axis) * obstacle.inverse_length_squared, 0.0, 1.0)
			var center := obstacle.a + obstacle.axis * t
			var distance := lerpf(obstacle.radius, obstacle.end_radius, t) + radius
			var offset := point - center
			if offset.length_squared() < distance * distance:
				var normal := offset.normalized()
				point = center + normal * distance
				group.velocity[i] -= normal * minf(0.0, group.velocity[i].dot(normal))
		var axis := point - points[i - 1]
		var length := axis.length()
		var rest := group.lengths[i]
		if length > rest * (1.0 + profile.strain_threshold):
			length = rest * profile.correction_ratio
			var outward := axis.normalized()
			group.velocity[i] -= outward * maxf(0.0, group.velocity[i].dot(outward))
		var direction := axis.normalized()
		if data.use_additional_data:
			var reference: Vector3 = swing * (targets[i] - targets[i - 1]).normalized()
			var angle := reference.angle_to(direction)
			var limit: float = data.angle_limit[i - 1]
			if angle > limit:
				var limited := reference.slerp(direction, limit / angle)
				var outward := (direction - limited).normalized()
				group.velocity[i] -= outward * maxf(0.0, group.velocity[i].dot(outward))
				direction = limited
			if not direction.is_zero_approx():
				swing = Quaternion(reference, direction) * swing
		points[i] = points[i - 1] + direction * length


func _apply_pose(rig: Skeleton3D, group: Group) -> void:
	var inverse := rig.global_basis.inverse()
	for i in group.bones.size():
		var bone := group.bones[i]
		if bone < 0:
			continue
		var axis := inverse * (group.points[i + 1] - group.points[i])
		if axis.is_zero_approx():
			continue
		var pose := rig.get_bone_global_pose(bone)
		# Minimal swing parallel-transports the frame, giving zero axial twist
		# for both CHR1 cloth panels. Preserve DDM local link translations.
		pose.basis = Basis(Quaternion(pose.basis.x.normalized(), axis.normalized())) * pose.basis
		rig.set_bone_global_pose(bone, pose)
