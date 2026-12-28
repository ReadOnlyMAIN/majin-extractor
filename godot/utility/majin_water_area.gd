extends Area3D
## Plays the console water sequence under the feet of the characters in this water.

## Height of a foot bone above its lowest position under which the foot is planted.
const PLANTED := 0.05
const LIFTED := 0.12
const SHOT_SECONDS := 1.0

## Water surface triangles in local space, in metres.
@export var triangles: PackedVector3Array
## Scene holding the sequence played at each step.
@export var splashes: PackedScene

var _walkers := {}
var _shots := {}
var _source: Node3D


func _ready() -> void:
	set_physics_process(false)
	body_entered.connect(_on_body_entered)
	body_exited.connect(_on_body_exited)
	var scene := splashes.instantiate()
	_source = scene.get_child(0) as Node3D
	scene.remove_child(_source)
	_source.owner = null
	scene.free()


func _notification(what: int) -> void:
	if what == NOTIFICATION_PREDELETE and _source:
		_source.free()


func _on_body_entered(body: Node3D) -> void:
	var skeletons := body.find_children("*", "Skeleton3D", true, false)
	if skeletons.is_empty():
		return
	var skeleton := skeletons[0] as Skeleton3D
	var feet: Array[Dictionary] = []
	for bone in _foot_bones(skeleton):
		feet.append({"bone": bone, "lowest": INF, "planted": true})
	_walkers[body] = {"skeleton": skeleton, "feet": feet, "last": body.global_position}
	set_physics_process(true)


func _on_body_exited(body: Node3D) -> void:
	_walkers.erase(body)


func _physics_process(delta: float) -> void:
	for body: Node3D in _walkers:
		var walker: Dictionary = _walkers[body]
		var skeleton: Skeleton3D = walker.skeleton
		var moving: bool = body.global_position.distance_squared_to(walker.last) > 0.0001 * delta
		walker.last = body.global_position
		for foot: Dictionary in walker.feet:
			var point := skeleton.global_transform * skeleton.get_bone_global_pose(foot.bone).origin
			var height := point.y - body.global_position.y
			foot.lowest = minf(foot.lowest, height)
			if height > foot.lowest + LIFTED:
				foot.planted = false
			elif not foot.planted and height < foot.lowest + PLANTED:
				foot.planted = true
				if moving:
					_splash(point, skeleton.global_rotation.y)
	for shot: Node3D in _shots.keys():
		_shots[shot].x += delta
		if _shots[shot].x > SHOT_SECONDS:
			_shots.erase(shot)
			shot.queue_free()
		else:
			for layer: GeometryInstance3D in shot.get_children():
				layer.set_instance_shader_parameter("shot", _shots[shot])
	if _walkers.is_empty() and _shots.is_empty():
		set_physics_process(false)


## Extracted rigs have numbered bones: the feet are the lowest rest bone of each side.
func _foot_bones(skeleton: Skeleton3D) -> Array[int]:
	var lowest := {}
	for bone in skeleton.get_bone_count():
		var rest := skeleton.get_bone_global_rest(bone).origin
		var side := signf(rest.x)
		if side != 0.0 and (not lowest.has(side) or rest.y < skeleton.get_bone_global_rest(lowest[side]).origin.y):
			lowest[side] = bone
	var feet: Array[int] = []
	feet.assign(lowest.values())
	return feet


## Returns the height of the water above a global point, or NAN outside the water.
func _surface(point: Vector3) -> float:
	var local := to_local(point)
	var flat := Vector2(local.x, local.z)
	for i in range(0, triangles.size(), 3):
		var a := triangles[i]
		var b := triangles[i + 1]
		var c := triangles[i + 2]
		if Geometry2D.point_is_inside_triangle(flat, Vector2(a.x, a.z), Vector2(b.x, b.z), Vector2(c.x, c.z)):
			return to_global(Vector3(local.x, a.y, local.z)).y
	return NAN


func _splash(foot: Vector3, heading: float) -> void:
	var surface := _surface(foot)
	# A foot bone sits above the sole: allow it to be a little over the water.
	if is_nan(surface) or foot.y > surface + 0.2:
		return
	var shot := _source.duplicate() as Node3D
	var state := Vector2(0.0, randi() % 1024)
	for layer: GeometryInstance3D in shot.get_children():
		layer.set_instance_shader_parameter("shot", state)
	add_child(shot)
	shot.global_position = Vector3(foot.x, surface + 0.04, foot.z)
	shot.global_rotation = Vector3(0.0, heading, 0.0)
	_shots[shot] = state
