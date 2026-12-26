extends Node3D
## Animation Lab attachments with user-confirmed equipment compatibility.
## Unmapped rigs with authored grips retain a restricted preview for identifying their equipment.

const HANDS := {"right": [41, 43, 45], "left": [11, 13, 15]}
const GRIP_BONES := {"right": "bone_250", "left": "bone_251"}
const STOW_BONES := {"right": "bone_253", "left": "bone_252"}
const COMPATIBILITY := {
	"chr1": {"right": ["chr900", "chr980", "chr990", "chr991", "chr992"], "left": ["chr905"]},
	"chr300": {"right": ["chr910"], "left": []},
	"chr301": {"right": ["chr910"], "left": ["chr920"]},
	"chr302": {"right": ["chr911"], "left": ["chr921"]},
	"chr303": {"right": ["chr912"], "left": ["chr922"]},
	"chr33": {"right": ["chr950", "chr951", "chr952"], "left": ["chr940", "chr941", "chr942"]},
	"chr580": {"right": ["chr960"], "left": []},
	"chr590": {"right": ["chr970"], "left": ["chr970"]},
}
const EXCLUSIVE_GROUPS := ["chr1", "chr33", "chr580", "chr590"]
const LEFT_HAND_ACCESSORIES := ["chr920", "chr921", "chr922"]
var character: Node3D
var rig: Skeleton3D
var catalog: Dictionary = {}
var selected := {"right": "none", "left": "none"}
var instances: Dictionary = {}
var stowed := {"right": false, "left": false}


func configure(target: Node3D, directory: String) -> void:
	clear()
	character = target
	for entry in ResourceLoader.list_directory(directory):
		if not entry.ends_with("/"):
			continue
		var folder := entry.trim_suffix("/")
		if folder.length() != 6 or not folder.begins_with("chr9") or not folder.substr(3).is_valid_int():
			continue
		var path := directory.path_join(folder).path_join(folder + ".glb")
		if ResourceLoader.exists(path, "PackedScene"):
			catalog[folder] = path
	update_attachment()


func clear() -> void:
	if is_instance_valid(rig) and rig.skeleton_updated.is_connected(_sync):
		rig.skeleton_updated.disconnect(_sync)
	rig = null
	character = null
	for instance in instances.values():
		instance.free()
	instances.clear()
	stowed = {"right": false, "left": false}
	catalog.clear()
	selected = {"right": "none", "left": "none"}


func character_id() -> String:
	if not is_instance_valid(character):
		return ""
	var id := character.scene_file_path.get_file().get_basename()
	if id.length() == 6 and id.substr(3).is_valid_int():
		if id.begins_with("chr1"):
			return "chr1"
	return id


func _is_exclusive(asset: String) -> bool:
	for group in EXCLUSIVE_GROUPS:
		var slots: Dictionary = COMPATIBILITY[group]
		if asset in slots.right or asset in slots.left:
			return true
	return false


func _equipment_group() -> String:
	var id := character_id()
	return "chr33" if id.length() == 6 and id.begins_with("chr33") and id.substr(3).is_valid_int() else id


func compatibility_confirmed() -> bool:
	return COMPATIBILITY.has(_equipment_group())


func supports(hand: String) -> bool:
	if not is_instance_valid(rig) or not rig.is_inside_tree():
		return false
	if compatibility_confirmed() and COMPATIBILITY[_equipment_group()][hand].is_empty():
		return false
	var chain: Array = HANDS[hand]
	var parent := rig.find_bone("bone_%03d" % chain[0])
	if parent < 0:
		return false
	for id in chain.slice(1):
		var bone := rig.find_bone("bone_%03d" % id)
		if bone < 0 or rig.get_bone_parent(bone) != parent:
			return false
		parent = bone
	var grip := rig.find_bone(GRIP_BONES[hand])
	return grip >= 0 and rig.get_bone_parent(grip) == parent


func available(hand: String) -> Array:
	if not supports(hand):
		return []
	var result: Array = []
	if compatibility_confirmed():
		for asset in COMPATIBILITY[_equipment_group()][hand]:
			if catalog.has(asset):
				result.append(asset)
	else:
		for asset in catalog:
			if not _is_exclusive(asset) and (asset in LEFT_HAND_ACCESSORIES) == (hand == "left"):
				result.append(asset)
	if result.is_empty():
		return []
	result.sort()
	result.push_front("none")
	return result


func can_stow(hand: String, asset: String) -> bool:
	if asset != "chr970" or character_id() != "chr590" or not supports(hand):
		return false
	var anchor := rig.find_bone(STOW_BONES[hand])
	var pelvis := rig.find_bone("bone_004")
	return anchor >= 0 and pelvis >= 0 and rig.get_bone_parent(anchor) == pelvis


func equip(hand: String, asset: String, store_at_hip := false) -> void:
	if not available(hand).has(asset) or (store_at_hip and not can_stow(hand, asset)):
		return
	if selected[hand] == asset:
		stowed[hand] = store_at_hip
		_sync()
		return
	# Load before removing the current equipment, so a failed import is harmless.
	var replacement: Node3D
	if asset != "none":
		var packed := load(catalog[asset]) as PackedScene
		if packed == null:
			return
		replacement = packed.instantiate() as Node3D
		if replacement == null:
			return
	if instances.has(hand):
		instances[hand].free()
		instances.erase(hand)
	selected[hand] = asset
	stowed[hand] = store_at_hip
	if replacement != null:
		replacement.name = hand.capitalize() + "Equipment"
		add_child(replacement)
		instances[hand] = replacement
	_sync()


func update_attachment() -> void:
	var target: Skeleton3D
	var id := character_id()
	var numbered := id.length() == 6 and id.begins_with("chr") and id.substr(3).is_valid_int()
	if id in ["chr1", "chr2"] or (numbered and not id.begins_with("chr9")):
		for mesh in character.find_children("*", "MeshInstance3D", true, false):
			if mesh.skin == null or not mesh.is_visible_in_tree():
				continue
			target = mesh.get_node_or_null(mesh.skeleton) as Skeleton3D
			if target != null:
				break
	if rig != target:
		if is_instance_valid(rig) and rig.skeleton_updated.is_connected(_sync):
			rig.skeleton_updated.disconnect(_sync)
		rig = target
		if is_instance_valid(rig):
			rig.skeleton_updated.connect(_sync)
	_sync()


func _sync() -> void:
	if not is_inside_tree():
		return
	for hand in instances:
		var instance: Node3D = instances[hand]
		instance.visible = can_stow(hand, selected[hand]) if stowed[hand] else supports(hand)
		if instance.visible:
			var bone := rig.find_bone(STOW_BONES[hand] if stowed[hand] else GRIP_BONES[hand])
			instance.global_transform = rig.global_transform * rig.get_bone_global_pose(bone)
