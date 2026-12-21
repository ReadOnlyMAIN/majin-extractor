@tool
extends SkeletonModifier3D
## CSR capsules can join two different animated bones. Update their endpoints
## after pose transfer/IK and before the spring simulator samples collisions.

@export var simulator_path := NodePath("../MajinSecondaryMotion")

func _ready() -> void:
	# Imported CHR1 rigs also run outside the armor scene. Equipped meshes
	# already follow their master and have this modifier disabled before entry.
	if Engine.is_editor_hint() or not active:
		return
	var rig := get_skeleton()
	if not rig:
		return
	var model := rig.get_parent()
	var path := model.scene_file_path
	var id := path.get_file().get_basename()
	if id.length() != 6 or not id.begins_with("chr1"):
		return
	var directory := path.get_base_dir().get_base_dir()
	var script_path := directory.path_join("player_armor.gd")
	if not ResourceLoader.exists(script_path):
		return
	var armor := load(script_path)
	if not (armor.ARMOR_PAIRS.has(id) or id in armor.ARMOR_PAIRS.values()):
		return
	# Wait until the skeleton has finished adding its imported children.
	rig.ready.connect(func():
		var playback := model.get_node_or_null("AnimationPlayer") as AnimationPlayer
		armor.install_physics(rig, playback, directory)
	, CONNECT_ONE_SHOT)


func _process_modification() -> void:
	var skeleton := get_skeleton()
	var simulator := get_node_or_null(simulator_path)
	if skeleton != null and simulator != null:
		update_collisions(skeleton, simulator)

func update_collisions(skeleton: Skeleton3D, simulator: Node) -> void:
	for collider in simulator.get_children():
		if not collider.has_meta("majin_csr_endpoints"):
			continue
		var entry: Dictionary = collider.get_meta("majin_csr_endpoints")
		var bone_a := skeleton.find_bone(entry["bone_a"])
		var bone_b := skeleton.find_bone(entry["bone_b"])
		if bone_a < 0 or bone_b < 0:
			continue
		var p: Array = entry["point_a"]
		var q: Array = entry["point_b"]
		var a := skeleton.get_bone_global_pose(bone_a) * Vector3(p[0], p[1], p[2])
		var b := skeleton.get_bone_global_pose(bone_b) * Vector3(q[0], q[1], q[2])
		var axis := b - a
		var length := axis.length()
		var radius := float(entry["radius"])
		collider.position = (a + b) * 0.5
		collider.quaternion = Quaternion(Vector3.UP, axis / length) if length > 0.000001 else Quaternion.IDENTITY
		collider.set("radius", radius)
		collider.set("height", length + 2.0 * radius)
