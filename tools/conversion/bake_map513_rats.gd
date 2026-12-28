extends "bake_cutscenes.gd"
## Convert the decoded rat segments to one native Godot animation library.


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var clips: Array = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var library := AnimationLibrary.new()
	for i in clips.size():
		var animation := Animation.new()
		animation.length = (clips[i].frames - 1) / 30.0
		for channel in clips[i].channels:
			_add(animation, "Skeleton3D:bone_%03d" % int(channel[0]), channel[1], channel[2])
		library.add_animation("segment_%d" % i, animation)
	quit(0 if ResourceSaver.save(library, args[1], ResourceSaver.FLAG_COMPRESS) == OK else 1)
