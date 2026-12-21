extends SceneTree
## Convert the extracted shot JSON to compressed, native Godot animation libraries.

const TYPES := {
	"translation": Animation.TYPE_POSITION_3D,
	"rotation": Animation.TYPE_ROTATION_3D,
	"scale": Animation.TYPE_SCALE_3D,
	"fov": Animation.TYPE_VALUE,
}


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	for scene in ["opening", "hiding", "falling"]:
		var folder := args[0].path_join(scene)
		var library := AnimationLibrary.new()
		for file in DirAccess.get_files_at(folder):
			var shot: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(folder.path_join(file)))
			var animation := Animation.new()
			animation.length = (shot.rotation.size() - 1) / 30.0
			for key in ["translation", "rotation", "fov"]:
				_add(animation, "Camera:fov" if key == "fov" else "Camera", key, shot[key])
			for i in shot.actors.size():
				var actor: Dictionary = shot.actors[i]
				var path := "Actor%d" % i
				_add(animation, path, "translation", [actor.translation])
				_add(animation, path, "rotation", [actor.rotation])
				for channel in actor.channels:
					_add(animation, path + "/Skeleton3D:bone_%03d" % int(channel[0]), channel[1], channel[2])
			library.add_animation(file.get_basename(), animation)
		var result := ResourceSaver.save(library, args[1].path_join(scene + ".res"), ResourceSaver.FLAG_COMPRESS)
		if result != OK:
			quit(1)
			return
	quit()


func _add(animation: Animation, path: String, kind: String, samples: Array) -> void:
	var track := animation.add_track(TYPES[kind])
	animation.track_set_path(track, path)
	var count := samples.size()
	if count == 2 and samples[0] == samples[1]:
		count = 1
	for i in count:
		var v: Array = samples[i]
		var time := i / 30.0
		match kind:
			"rotation":
				animation.rotation_track_insert_key(track, time, Quaternion(v[0], v[1], v[2], v[3]).normalized())
			"translation":
				animation.position_track_insert_key(track, time, Vector3(v[0], v[1], v[2]) * 0.01)
			"scale":
				animation.scale_track_insert_key(track, time, Vector3(v[0], v[1], v[2]))
			"fov":
				animation.track_insert_key(track, time, v[0])
