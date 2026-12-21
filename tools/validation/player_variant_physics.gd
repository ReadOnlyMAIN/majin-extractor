extends SceneTree
## Verify every standalone model and every armor pairing on the shared master.

const DIRECTORY := "res://original_files/decoded/chara/"
const Armor := preload("res://original_files/decoded/chara/player_armor.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var hero := (load(DIRECTORY + "chr1.tscn") as PackedScene).instantiate()
	root.add_child(hero)
	var master := hero.get_node("AnimationRig/Skeleton3D/PS3SoftBody")
	for cinematic in Armor.ARMOR_PAIRS:
		hero.set("body", cinematic)
		for clean in [true, false]:
			hero.set("cinematic_render", clean)
			var id: String = cinematic if clean else Armor.ARMOR_PAIRS[cinematic]
			var actor := (load(DIRECTORY + id + "/" + id + ".glb") as PackedScene).instantiate()
			root.add_child(actor)
			var rig := actor.get_node("Skeleton3D") as Skeleton3D
			var solver = rig.get_node("PS3SoftBody")
			assert(solver.active and solver.profile == master.get("profile"))
			var visible_rig = hero.get("_pieces").body.get_node("Skeleton3D")
			assert(not visible_rig.has_node("PS3SoftBody"))
			for skeleton in [rig, visible_rig]:
				for node in skeleton.get_children():
					if node is SkeletonModifier3D and node != solver:
						assert(not node.active)
			var names := {}
			for group in solver.groups:
				for bone in group.bones:
					if bone >= 0:
						var bone_name := rig.get_bone_name(bone)
						assert(visible_rig.find_bone(bone_name) >= 0)
						names[bone_name] = true
			assert(names.size() == 53 and solver.obstacles.size() == 18)
			var source := master.get_parent() as Skeleton3D
			var before: int = master.get("simulation_steps")
			await source.skeleton_updated
			var moved := 0
			for bone_name in names:
				var a := source.find_bone(bone_name)
				var b: int = visible_rig.find_bone(bone_name)
				var deformation := source.get_bone_global_pose(a) * source.get_bone_global_rest(a).affine_inverse()
				var expected: Transform3D = deformation * visible_rig.get_bone_global_rest(b)
				var actual: Transform3D = visible_rig.get_bone_global_pose(b)
				assert(expected.origin.distance_to(actual.origin) < 0.0001)
				assert(expected.basis.x.distance_to(actual.basis.x) < 0.0001)
				if deformation.basis.x.distance_to(Vector3.RIGHT) > 0.001:
					moved += 1
			assert(moved > 0)
			await process_frame
			await process_frame
			assert(master.get("simulation_steps") > before)
			assert(solver.simulation_steps > 0)
			print(id, " passed ", names.size(), " bones")
			actor.free()
	hero.free()
	quit()
