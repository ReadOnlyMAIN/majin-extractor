extends SceneTree
## Package the already compressed Vorbis streams without exporting their PS3 sources.

func _initialize() -> void:
	var output := OS.get_cmdline_user_args()[0]
	if DirAccess.make_dir_recursive_absolute(output) != OK:
		quit(1)
		return
	var tracks := DirAccess.get_files_at("res://language_packs/ja/cutscenes")
	if tracks.is_empty():
		quit(1)
		return
	for locale in ["ja", "en", "fr", "de", "es", "it", "pt", "nl", "ru"]:
		var pack := PCKPacker.new()
		var path := output.path_join(locale + ".pck")
		if locale != "ja" and pack.pck_start(path) != OK:
			quit(1)
			return
		for file in tracks:
			var source := "res://language_packs/%s/cutscenes/%s" % [locale, file]
			var stream := load(source) as AudioStreamOggVorbis
			if not stream or stream.loop or stream.get_length() <= 0.0:
				push_error("Expected Vorbis stream: " + source)
				quit(1)
				return
			var target := "res://downloaded_voices/%s/%s" % [locale, file]
			if locale != "ja" and pack.add_file(target, source) != OK:
				quit(1)
				return
		if locale != "ja" and pack.flush() != OK:
			quit(1)
			return
		print(locale, ": ", tracks.size(), " Vorbis tracks")
	quit()
