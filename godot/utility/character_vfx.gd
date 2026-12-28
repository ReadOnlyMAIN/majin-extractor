extends Node3D
## Replays the console effects of a character: tar puddles left on the floor and the
## bubbles popping on it under its joints.
##
## The puddles, the bubbles and the joints carrying them come from the game files.
## The spacing of the trail and the strands to the feet are reconstructions: the console
## code which lays the puddles is not decoded.

## Horizontal travel of a joint before it leaves a new puddle, in metres.
const STEP := 0.6
## No new puddle within this distance of a recent one.
const SPACING := 0.35
## Seconds between two drops of a joint which stays in place.
const REST := Vector2(2.5, 5.0)
## Console puddles live ten seconds: this caps the draw calls of a running character.
const LIMIT := 40
const PLANTED := 0.04
## Stretch of a strand: hidden below, broken above, in metres.
const SLACK := 0.07
const SNAP := 0.6
const SETTLE := 0.3
const RECOIL := 0.2
const SEGMENTS := 8
const STRANDS := 3

## Scene holding every sequence of the character, one child per effect.
@export var effects: PackedScene
## Dictionaries with the "effect", "joint" and "offset" (cm) of each puddle source.
@export var ground: Array = []
## Set it before the node enters the tree. Off by default: no such trail was seen on the console enemies which were observed.
@export var traces_enabled := false
## Procedural threads between the feet and the floor. The game has none: off by default.
@export var strands_enabled := false
@export var strand_material: Material
## Half width of a strand where it leaves the foot or the floor, in metres.
@export var strand_width := 0.028

var _skeleton: Skeleton3D
var _templates := {}
var _sources: Array[Dictionary] = []
var _feet: Array[Dictionary] = []
var _shots: Array[Dictionary] = []
var _mesh := ImmediateMesh.new()
var _drawn: MeshInstance3D


func _ready() -> void:
	_skeleton = get_parent() as Skeleton3D
	if not _skeleton or not effects:
		set_process(false)
		return
	if traces_enabled:
		_find_sources()
	if strands_enabled and not ground.is_empty():
		for bone in _foot_bones():
			_feet.append({"bone": bone, "lowest": INF, "anchor": Vector3.INF, "recoil": 0.0,
					"tip": Vector3.ZERO})
		_drawn = MeshInstance3D.new()
		_drawn.mesh = _mesh
		_drawn.top_level = true
		_drawn.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(_drawn)
		_drawn.global_transform = Transform3D.IDENTITY
	set_process(_is_busy())


## Without a trail, a strand or a running sequence there is nothing to update.
func _is_busy() -> bool:
	return traces_enabled or strands_enabled or not _shots.is_empty()


## Build the sequences on first use: most characters on screen never play one.
func _load_templates() -> void:
	if not _templates.is_empty() or not effects:
		return
	var scene := effects.instantiate()
	for child in scene.get_children():
		scene.remove_child(child)
		child.owner = null
		_templates[String(child.name).trim_prefix("Effect").to_int()] = child
	scene.free()


func _find_sources() -> void:
	_load_templates()
	for entry: Dictionary in ground:
		var bone := _skeleton.find_bone("bone_%03d" % int(entry.joint))
		if bone >= 0 and _templates.has(int(entry.effect)):
			_sources.append({"bone": bone, "effect": int(entry.effect), "last": Vector3.INF,
					"reach": absf(entry.offset[1]) / 100.0 + 0.5, "wait": randf() * REST.y,
					"attached": _attach(int(entry.effect))})


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for template: Node in _templates.values():
			template.free()


## The console keeps a sequence on its joint: its short lived layers, the tar
## bubbles, repeat there while its puddles are left along the trail.
func _attach(effect: int) -> Node3D:
	var node := (_templates[effect] as Node3D).duplicate() as Node3D
	node.top_level = true
	add_child(node)
	for layer: GPUParticles3D in node.find_children("*", "GPUParticles3D", true, false):
		if _is_persistent(layer):
			layer.queue_free()
		else:
			layer.one_shot = false
			layer.explosiveness = 0.0
			layer.emitting = true
	return node


func _is_persistent(layer: GPUParticles3D) -> bool:
	return (layer.process_material as ShaderMaterial).get_shader_parameter("persistent") == true


## Effect numbers which `play` accepts.
func available_effects() -> Array:
	_load_templates()
	var numbers := _templates.keys()
	numbers.sort()
	return numbers


## Play one sequence of the character once, at a global transform.
func play(effect: int, at: Transform3D) -> Node3D:
	_load_templates()
	if not _templates.has(effect):
		return null
	var shot := (_templates[effect] as Node3D).duplicate() as Node3D
	shot.top_level = true
	add_child(shot)
	# The particles are born in world space: move the emitters before they start.
	shot.global_transform = at
	var lifetime := 0.0
	# One seed for the whole sequence, so that children still find their parent.
	var chance := randi()
	for layer: GPUParticles3D in shot.find_children("*", "GPUParticles3D", true, false):
		if layer.use_fixed_seed:
			layer.seed = chance
		if _is_persistent(layer):
			# Play the looping part once, then the end of the sequence.
			layer.interp_to_end = 1.0
			var ticks: int = (layer.process_material as ShaderMaterial).get_shader_parameter("lifetime")
			lifetime = maxf(lifetime, ticks / 30.0)
		else:
			lifetime = maxf(lifetime, layer.lifetime * (2.0 - layer.explosiveness))
		layer.restart(true)
	_shots.append({"node": shot, "age": 0.0, "lifetime": lifetime})
	set_process(true)
	return shot


func _process(delta: float) -> void:
	for i in range(_shots.size() - 1, -1, -1):
		_shots[i].age += delta
		if _shots[i].age > _shots[i].lifetime:
			_shots[i].node.queue_free()
			_shots.remove_at(i)
	if not _is_busy():
		set_process(false)
		return
	_mesh.clear_surfaces()
	if not is_visible_in_tree():
		return
	for source in _sources:
		var point := _bone_position(source.bone)
		source.attached.global_position = _floor(point, source.reach)
		_drip(source, delta)
	if strands_enabled:
		_stretch(delta)


func _bone_position(bone: int) -> Vector3:
	return _skeleton.global_transform * _skeleton.get_bone_global_pose(bone).origin


## Floor under a point. Without collision, the floor is the origin of the model.
func _floor(point: Vector3, reach := 2.5) -> Vector3:
	var query := PhysicsRayQueryParameters3D.create(point, point + Vector3.DOWN * reach)
	var parent := get_parent()
	while parent:
		if parent is CollisionObject3D:
			query.exclude = [parent.get_rid()]
			break
		parent = parent.get_parent()
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	return hit.position if hit else Vector3(point.x, _skeleton.global_position.y, point.z)


func _drip(source: Dictionary, delta: float) -> void:
	var point := _bone_position(source.bone)
	if source.last == Vector3.INF:
		source.last = point
	source.wait -= delta
	var moved: bool = Vector2(point.x - source.last.x, point.z - source.last.z).length() > STEP
	if not moved and source.wait > 0.0:
		return
	source.last = point
	source.wait = randf_range(REST.x, REST.y)
	var floor_point := _floor(point, source.reach)
	for state in _shots:
		if state.age < 3.0 and state.node.global_position.distance_to(floor_point) < SPACING:
			return
	if _shots.size() >= LIMIT:
		_shots[0].node.queue_free()
		_shots.remove_at(0)
	# A few millimetres above the floor, and apart from each other, against z-fighting.
	var lift := Vector3.UP * randf_range(0.004, 0.012)
	play(source.effect, Transform3D(Basis(Vector3.UP, randf() * TAU), floor_point + lift))


## Extracted rigs have numbered bones: the feet are the lowest rest bone of each side.
func _foot_bones() -> Array[int]:
	var lowest := {}
	for bone in _skeleton.get_bone_count():
		var rest := _skeleton.get_bone_global_rest(bone).origin
		var side := signf(rest.x) if absf(rest.x) > 0.02 else 0.0
		if side != 0.0 and (not lowest.has(side)
				or rest.y < _skeleton.get_bone_global_rest(lowest[side]).origin.y):
			lowest[side] = bone
	var feet: Array[int] = []
	feet.assign(lowest.values())
	return feet


## A foot lifting from the floor pulls tar strands until they break.
func _stretch(delta: float) -> void:
	var strands: Array[PackedVector3Array] = []
	var widths: Array[float] = []
	for foot in _feet:
		var point := _bone_position(foot.bone)
		var floor_point := _floor(point + Vector3.UP * 0.5)
		var height := point.y - floor_point.y
		foot.lowest = minf(foot.lowest, height)
		var planted: bool = height < foot.lowest + PLANTED
		if foot.anchor == Vector3.INF:
			if planted:
				foot.anchor = floor_point
			continue
		if planted:
			# The tar of a resting foot settles back under it.
			foot.anchor = foot.anchor.move_toward(floor_point, SETTLE * delta)
		var sole := point
		# The strands hang from the ankle down to where the foot stood.
		var ankle := _bone_position(maxi(_skeleton.get_bone_parent(foot.bone), 0))
		var length := Vector2(sole.x - foot.anchor.x, sole.z - foot.anchor.z).length() + maxf(height - foot.lowest, 0.0)
		if foot.recoil == 0.0:
			if length < SLACK:
				continue
			if length > SNAP:
				foot.recoil = RECOIL
				foot.tip = sole
		for i in STRANDS:
			var turn: float = TAU * i / STRANDS + foot.bone
			var spread := Vector3(cos(turn), 0.0, sin(turn)) * 0.045
			if foot.recoil == 0.0:
				var thin := 1.0 - 0.75 * clampf(length / SNAP, 0.0, 1.0)
				var top := ankle.lerp(sole, float(i) / STRANDS)
				strands.append(_curve(top, foot.anchor + spread, 0.06 * (i + 1) * length, floor_point.y))
				widths.append(thin)
			else:
				# Both halves of a broken strand shrink toward their end.
				var rest: float = foot.recoil / RECOIL
				var middle: Vector3 = (foot.tip + foot.anchor) * 0.5
				var low: Vector3 = foot.anchor + spread
				var high := ankle.lerp(sole, float(i) / STRANDS)
				strands.append(_curve(low, low.lerp(middle, rest), 0.0, floor_point.y))
				widths.append(0.6 * rest)
				strands.append(_curve(high, high.lerp(middle, rest), 0.0, floor_point.y))
				widths.append(0.6 * rest)
		if foot.recoil > 0.0:
			foot.recoil -= delta
			if foot.recoil <= 0.0:
				foot.anchor = Vector3.INF
				foot.recoil = 0.0
	var camera := get_viewport().get_camera_3d()
	if strands.is_empty() or not camera:
		return
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLES, strand_material)
	for i in strands.size():
		_ribbon(strands[i], widths[i], camera.global_position)
	_mesh.surface_end()


func _curve(from: Vector3, to: Vector3, sag: float, floor_height: float) -> PackedVector3Array:
	var points := PackedVector3Array()
	for i in SEGMENTS + 1:
		var t := float(i) / SEGMENTS
		var point := from.lerp(to, t) + Vector3.DOWN * sag * sin(PI * t)
		point.y = maxf(point.y, floor_height + 0.006)
		points.append(point)
	return points


## Camera facing tube silhouette, thick at both ends and thin in the middle.
func _ribbon(points: PackedVector3Array, width: float, eye: Vector3) -> void:
	var left := PackedVector3Array()
	var right := PackedVector3Array()
	var normals := PackedVector3Array()
	var sides := PackedVector3Array()
	for i in points.size():
		var along := points[mini(i + 1, points.size() - 1)] - points[maxi(i - 1, 0)]
		var view := (eye - points[i]).normalized()
		var side := along.cross(view).normalized()
		var end := absf(2.0 * i / (points.size() - 1) - 1.0)
		var half := strand_width * width * (0.35 + 0.65 * end * end * end)
		left.append(points[i] - side * half)
		right.append(points[i] + side * half)
		sides.append(side)
		normals.append(view)
	for i in points.size() - 1:
		for corner: Array in [[left, i, -1.0], [right, i, 1.0], [right, i + 1, 1.0],
				[left, i, -1.0], [right, i + 1, 1.0], [left, i + 1, -1.0]]:
			var index: int = corner[1]
			# Normals lean to the edges so that the flat ribbon shades like a wet thread.
			_mesh.surface_set_normal((normals[index] + sides[index] * corner[2]).normalized())
			_mesh.surface_add_vertex(corner[0][index])
