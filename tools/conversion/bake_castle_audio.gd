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
		var path := args[1].path_join(file.get_basename() + ".res")
		if ResourceSaver.save(stream, path) != OK:
			push_error("Cannot write " + path)
			quit(1)
			return
	quit()
