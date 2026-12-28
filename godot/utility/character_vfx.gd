extends Node3D
## Replays the console effects of a character: the drops of tar under its drips, and the
## sticky tar which stretches between a lifted heel and the floor.
##
## The meshes, tracks and joints come from the game files. The console code starting them
## is not decoded: the moments, the breaking length and the size of the drops are fitted
## on a capture of the castle cutscene.

## Effect of the tar stretched from a joint, and effect whose second layer is a drop.
const GUM := 139
const DROP := 900
## Seconds between two drops under one joint, as long as the cycle of its drips.
const REST := Vector2(1.8, 2.8)
const DROP_SCALE := Vector3(1.3, 0.8, 1.3)
const DROP_SPEED := 0.65
## No effect on the floor further than this from the camera, in metres.
const RANGE := 30.0
## Height of the heel over its lowest position at which it lands, and at which it leaves.
const PLANTED := 0.02
const LIFTED := 0.035
## Length at which the sticky tar breaks, in metres, and seconds it takes to fall.
const SNAP := 0.55
const RECOIL := 0.13
## Length of the tar left on the floor once broken.
const REMNANT := 0.05
## Brings out the grey green highlights which the capture shows under the castle lights.
const GUM_SHADE := Vector4(1.4, 1.8, 1.5, 0.9)
## Length of the mesh of the sticky tar, which the console code stretches, in metres.
const GUM_LENGTH := 0.01

## Scene holding every sequence of the character, one child per effect.
@export var effects: PackedScene
## Numbers of the joints which drip.
@export var drip_joints: Array = []
## Drops on the floor. Set it before the node enters the tree.
@export var drops_enabled := true
## Sticky tar under the feet. Set it before the node enters the tree.
@export var gum_enabled := true

var _skeleton: Skeleton3D
var _templates := {}
var _sources: Array[Dictionary] = []
var _feet: Array[Dictionary] = []
var _shots: Array[Dictionary] = []


func _ready() -> void:
	_skeleton = get_parent() as Skeleton3D
	if _skeleton and effects and not drip_joints.is_empty():
		_load_templates()
		if drops_enabled and _templates.has(DROP):
			_create_drops()
		if gum_enabled and _templates.has(GUM):
			for toe in _foot_bones():
				# The toes barely leave the floor in a walk, the heel does.
				_feet.append({"heel": _skeleton.get_bone_parent(toe), "lowest": INF, "planted": true,
						"anchor": Vector3.INF, "tip": Vector3.ZERO, "recoil": 0.0, "broken": true,
						# The tar of the last step still fades when the next one starts.
						"gum": _create_gum(), "spare": _create_gum()})
	set_process(_is_busy())


## Without feet, joints or a running sequence there is nothing to update.
func _is_busy() -> bool:
	return not (_feet.is_empty() and _sources.is_empty() and _shots.is_empty())


func _load_templates() -> void:
	if not _templates.is_empty() or not effects:
		return
	var scene := effects.instantiate()
	for child in scene.get_children():
		scene.remove_child(child)
		child.owner = null
		_templates[String(child.name).trim_prefix("Effect").to_int()] = child
	scene.free()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE:
		for template: Node in _templates.values():
			template.free()


func _create_drops() -> void:
	var layer: GPUParticles3D
	for child: GPUParticles3D in (_templates[DROP] as Node).get_children():
		if not _is_persistent(child):
			layer = child
	for joint in drip_joints:
		var bone := _skeleton.find_bone("bone_%03d" % int(joint))
		if bone < 0 or not layer:
			continue
		var drop := layer.duplicate() as GPUParticles3D
		drop.top_level = true
		drop.speed_scale = DROP_SPEED
		add_child(drop)
		_sources.append({"bone": bone, "drop": drop, "wait": randf() * REST.y})


func _create_gum() -> GPUParticles3D:
	var gum := (_templates[GUM] as Node).get_child(0).duplicate() as GPUParticles3D
	gum.top_level = true
	# Both ends move while the particle lives, so that it has to follow its node.
	gum.local_coords = true
	gum.extra_cull_margin = SNAP
	gum.process_material = gum.process_material.duplicate()
	(gum.process_material as ShaderMaterial).set_shader_parameter("shade", GUM_SHADE)
	add_child(gum)
	return gum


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
	var camera := get_viewport().get_camera_3d()
	if not is_visible_in_tree() or not camera \
			or camera.global_position.distance_to(_skeleton.global_position) > RANGE:
		return
	for source in _sources:
		source.wait -= delta
		if source.wait <= 0.0:
			source.wait = randf_range(REST.x, REST.y)
			var point := _floor(_bone_position(source.bone)) + Vector3.UP * 0.004
			var turn := Basis(Vector3.UP, randf() * TAU).scaled(DROP_SCALE)
			source.drop.global_transform = Transform3D(turn, point)
			source.drop.restart()
	for foot in _feet:
		_step(foot, delta)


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


## The tar splashes around a landing heel, then stretches from the leaving one until it
## breaks and falls. What is left on the floor fades with the age of the particle.
func _step(foot: Dictionary, delta: float) -> void:
	var heel := _bone_position(foot.heel)
	var floor_point := _floor(heel + Vector3.UP * 0.5)
	var height := heel.y - floor_point.y
	foot.lowest = minf(foot.lowest, height)
	height -= foot.lowest
	if (not foot.planted and height < PLANTED) or (foot.planted and height > LIFTED):
		foot.planted = not foot.planted
		var fresh: GPUParticles3D = foot.spare
		foot.spare = foot.gum
		foot.gum = fresh
		foot.anchor = floor_point
		foot.broken = false
		foot.recoil = 0.0
		fresh.restart()
	if foot.broken:
		if foot.recoil > 0.0:
			foot.recoil = maxf(foot.recoil - delta, 0.0)
			var rest: Vector3 = foot.anchor + Vector3.UP * REMNANT
			_stretch(foot, rest.lerp(foot.tip, foot.recoil / RECOIL))
		return
	if heel.distance_to(foot.anchor) > SNAP:
		foot.broken = true
		foot.recoil = RECOIL
		foot.tip = heel
	_stretch(foot, heel)


func _stretch(foot: Dictionary, to: Vector3) -> void:
	_pull(foot.gum, foot.anchor, to)
	if not foot.planted:
		# The splash of the landing is still there: it leaves with the foot.
		_pull(foot.spare, foot.anchor, to)


## Stretch the mesh along its Z axis, from the heel to its wide end on the floor.
func _pull(gum: GPUParticles3D, from: Vector3, to: Vector3) -> void:
	var axis := from - to
	var length := axis.length()
	if length < 0.001:
		return
	axis /= length
	var side := axis.cross(Vector3.FORWARD if absf(axis.z) < 0.9 else Vector3.RIGHT).normalized()
	gum.global_transform = Transform3D(Basis(side, axis.cross(side), axis), to)
	# The longer the tar, the thinner.
	var width := lerpf(1.0, 0.7, clampf(length / SNAP, 0.0, 1.0))
	gum.set_instance_shader_parameter("stretch", Vector3(width, width, length / GUM_LENGTH))
