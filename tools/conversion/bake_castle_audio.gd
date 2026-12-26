extends SceneTree
## Save Godot audio streams with the original loop points baked in.

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var loop_start := FileAccess.get_file_as_string(args[0].path_join("loop.txt")).to_float()
	for file in DirAccess.get_files_at(args[0]):
		if not file.ends_with(".ogg"):
			continue
		var stream := AudioStreamOggVorbis.load_from_file(args[0].path_join(file))
		if not stream or stream.get_length() <= 0.0:
			push_error("Cannot decode " + file)
			quit(1)
			return
		stream.loop = file.begins_with("ambience_") or file == "music.ogg"
		if file == "music.ogg":
			stream.loop_offset = loop_start
		var directory := args[1].path_join("cutscenes/audio")
		var name := file.get_basename()
		if not stream.loop:
			directory = args[1].path_join("language_packs/%s/cutscenes" % name.get_slice("_", 1))
			name = name.get_slice("_", 0)
		if DirAccess.make_dir_recursive_absolute(directory) != OK:
			push_error("Cannot create " + directory)
			quit(1)
			return
		if not stream.loop and not directory.ends_with("/ja/cutscenes"):
			var marker := FileAccess.open(directory.get_base_dir().path_join(".gdignore"), FileAccess.WRITE)
			if not marker:
				quit(1)
				return
			marker.close()
		var path := directory.path_join(name + ".res")
		if ResourceSaver.save(stream, path) != OK:
			push_error("Cannot write " + path)
			quit(1)
			return
	quit()
