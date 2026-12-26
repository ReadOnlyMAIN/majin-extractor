extends SceneTree
## Run against the full imported CHR roster with Godot --headless --script.

const EXCLUSIVE_ITEMS := ["chr940", "chr941", "chr942", "chr950", "chr951", "chr952", "chr960", "chr970"]
const EXPECTED := {
	"chr33": [["none", "chr950", "chr951", "chr952"], ["none", "chr940", "chr941", "chr942"]],
	"chr580": [["none", "chr960"], []],
	"chr590": [["none", "chr970"], ["none", "chr970"]],
}


func _initialize() -> void:
	_validate.call_deferred()


func _validate() -> void:
	var lab := (load("res://animation_lab/animation_lab.tscn") as PackedScene).instantiate()
	root.add_child(lab)
	await process_frame
	var hands = lab.hand_equipment
	var failed := false
	for id in ["chr1", "chr301", "chr2", "chr310", "chr330", "chr331", "chr332", "chr570", "chr580", "chr590", "chr340", "chr300"]:
		var file: String = id + ".tscn" if id.length() == 4 else id + "/" + id + ".glb"
		var index: int = lab.paths.find(lab.characters_directory.path_join(file))
		if index < 0:
			push_error("Missing " + id)
			failed = true
			continue
		lab._select_character(index)
		await process_frame
		if not hands.instances.is_empty():
			push_error("Stale equipment on " + id)
			failed = true
		for hand in ["right", "left"]:
			var right: bool = hand == "right"
			var item := "chr910" if right else "chr920"
			if id == "chr1":
				item = "chr900" if right else "chr905"
			var options: Array = hands.available(hand)
			var group: String = "chr33" if id.begins_with("chr33") else id
			var allowed: Array = EXPECTED[group][0 if right else 1] if EXPECTED.has(group) else []
			for asset in EXCLUSIVE_ITEMS:
				if asset not in allowed:
					hands.equip(hand, asset)
					if asset in options or hands.instances.has(hand):
						push_error("Forbidden %s on %s %s" % [asset, id, hand])
						failed = true
			if EXPECTED.has(group):
				if options != allowed or not hands.compatibility_confirmed():
					push_error("Wrong equipment for %s %s: %s" % [id, hand, options])
					failed = true
					continue
				if allowed.is_empty():
					continue
				item = allowed[1]
			if (id == "chr340" and right) or (id == "chr300" and not right):
				if not options.is_empty():
					push_error("Unexpected slot on " + id)
					failed = true
				continue
			if item not in options or (id != "chr1" and "chr900" in options):
				push_error("Unexpected options for %s %s: %s" % [id, hand, options])
				failed = true
				continue
			lab._equip_weapon(options.find(item), hand)
			if id in ["chr1", "chr2"]:
				lab._customize(1 if right else 0, "body")
			if id == "chr1":
				lab._change_render_mode(not right)
			lab._seek(0.25)
			await process_frame
			var rig: Skeleton3D = hands.rig
			var bone := rig.find_bone("bone_250" if right else "bone_251")
			var grip := rig.global_transform * rig.get_bone_global_pose(bone)
			if not hands.instances.has(hand) or not hands.instances[hand].global_transform.is_equal_approx(grip):
				push_error("Incorrect grip on %s %s" % [id, hand])
				failed = true
			hands.equip(hand, "none")
			if hands.instances.has(hand):
				push_error("Failed to remove " + item)
				failed = true
			hands.equip(hand, item)
		if id == "chr590" and (hands.instances.size() != 2 or hands.instances.right == hands.instances.left):
			push_error("Expected independent chr970 instances in both hands")
			failed = true
		if id == "chr590" and hands.instances.size() == 2:
			if not await _check_stowing(lab):
				push_error("Incorrect chr590 stow or draw")
				failed = true
		print(id, " ", hands.selected)
	quit(1 if failed else 0)


func _check_stowing(lab: Node) -> bool:
	var hands = lab.hand_equipment
	var original: Dictionary = hands.instances.duplicate()
	for hand in ["right", "left"]:
		var menu: OptionButton = lab.equipment.get_node(hand.capitalize() + "Weapon")
		if menu.item_count != 3:
			return false
		menu.item_selected.emit(2)
		if hand == "right" and hands.stowed.left:
			return false
	for time in [0.0, 0.25, 0.5]:
		lab._seek(time)
		await process_frame
		var rig: Skeleton3D = hands.rig
		for hand in ["right", "left"]:
			var hip := rig.find_bone("bone_253" if hand == "right" else "bone_252")
			var pose := rig.global_transform * rig.get_bone_global_pose(hip)
			if not original[hand].global_transform.is_equal_approx(pose):
				return false
	lab._equip_weapon(1, "right")
	var skeleton: Skeleton3D = hands.rig
	var grip := skeleton.global_transform * skeleton.get_bone_global_pose(skeleton.find_bone("bone_250"))
	if not original.right.global_transform.is_equal_approx(grip) or not hands.stowed.left:
		return false
	lab._equip_weapon(0, "left")
	return not hands.instances.has("left") and not hands.stowed.left and hands.instances.right == original.right
