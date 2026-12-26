extends SceneTree
## Use a disposable profile and pass the directory of generated voice PCKs.

const Voices := preload("res://language_packs/voice_packs.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or FileAccess.file_exists(Voices.SETTINGS) or DirAccess.dir_exists_absolute(Voices.DIRECTORY):
		push_error("Use an empty profile and supply the voice pack directory.")
		quit(1)
		return
	var menu := preload("res://main_menu/main_menu.tscn").instantiate()
	root.add_child(menu)
	var audio := preload("res://cutscenes/castle_audio.gd").new()
	root.add_child(audio)
	TranslationServer.set_locale("fr")
	_check(audio, "ja")
	menu._show_page("packs")
	menu._choose(2)
	assert(menu.page == "voices")
	DirAccess.make_dir_recursive_absolute(Voices.DIRECTORY)
	for level in Voices.levels():
		var locale: String = Voices.Catalog.PACKS[level].locale
		var path := Voices.pack_path(level)
		var err := DirAccess.copy_absolute(args[0].path_join(locale + ".pck"), path + ".part")
		assert(err == OK)
		if level not in menu._pack_levels():
			menu._choose(4)
		var index: int = menu._pack_levels().find(level)
		menu._choose(index)
		var result: Array = await menu.downloader.completed
		assert(result == [level, OK])
		assert(Voices.selected() == 0)
		menu._choose(index)
		assert(menu.page == "remove")
		menu._choose(0)
		assert(not FileAccess.file_exists(path))
		err = DirAccess.copy_absolute(args[0].path_join(locale + ".pck"), path)
		assert(err == OK)
	menu._show_page("options")
	menu.options.choose(7)
	for level in Voices.levels():
		menu.options.adjust(1, 1)
		assert(Voices.selected() == level)
		_check(audio, Voices.Catalog.PACKS[level].locale)
		assert(Voices.remove_pack(level) == ERR_ALREADY_IN_USE)
	menu.options.reset_group()
	assert(Voices.selected() == 0)
	_check(audio, "ja")
	menu.queue_free()
	audio.queue_free()
	await create_timer(0.5).timeout
	print("Voice menu and playback passed")
	quit()


func _check(audio: Node, locale: String) -> void:
	var prefix := "res://language_packs/ja/cutscenes/" if locale == "ja" else "res://downloaded_voices/%s/" % locale
	for index in audio.DEMOS.size():
		audio.play_demo(index)
		var stream: AudioStream = audio._demo.stream
		assert(audio._demo.playing and stream is AudioStreamOggVorbis and not stream.loop)
		assert(stream.resource_path == prefix + audio.DEMOS[index] + ".res")
		audio.resume_level()
