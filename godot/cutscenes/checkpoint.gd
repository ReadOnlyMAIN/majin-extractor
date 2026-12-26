extends RefCounted

const PATH := "user://castle_checkpoint.cfg"


static func read() -> Dictionary:
	var config := ConfigFile.new()
	if config.load(PATH) != OK:
		return {}
	var next: Variant = config.get_value("castle", "next", 0)
	var pose: Variant = config.get_value("castle", "pose", null)
	if next is int and next in [1,2,3] and pose is Transform3D and pose.is_finite():
		return {"next": next, "pose": pose}
	return {}


static func available() -> bool:
	return not read().is_empty()


static func write(next: int, pose: Transform3D) -> void:
	var config := ConfigFile.new()
	config.set_value("castle", "next", next)
	config.set_value("castle", "pose", pose)
	if config.save(PATH) != OK:
		push_warning("Could not save castle checkpoint")
