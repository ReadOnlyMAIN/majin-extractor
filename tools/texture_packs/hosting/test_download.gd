extends SceneTree

const DOWNLOADER := preload("res://texture_packs/pack_downloader.gd")
const MANAGER := preload("res://texture_packs/texture_pack_manager.gd")
const Voices := preload("res://language_packs/voice_packs.gd")
var client := DOWNLOADER.new()
var interrupt := true

func _initialize() -> void:
	call_deferred("_test")

func _test() -> void:
	root.add_child(client)
	client.progress.connect(_progress)
	var textures := [] if "--voices-only" in OS.get_cmdline_user_args() else [2, 2, 4]
	for level in textures:
		var err := client.download(level)
		if err != OK or client.download(level) != ERR_BUSY:
			print("Unexpected start ", error_string(err))
			quit(1)
			return
		var result: Array = await client.completed
		print("Download ", level, " ", error_string(result[1]))
		if interrupt:
			interrupt = false
			if result[1] != ERR_SKIP or MANAGER.available_qualities() != [0]:
				quit(1)
				return
			var file := FileAccess.open(MANAGER.pack_path(2) + ".part", FileAccess.READ_WRITE)
			file.seek(8388608)
			file.store_32(1234)
			file.close()
		elif result[1] != OK or FileAccess.get_sha256(MANAGER.pack_path(level)) != MANAGER.PACKS[level] or MANAGER._manifest(level).is_empty():
			quit(1)
			return
	for level in Voices.levels():
		if client.download(level) != OK:
			quit(1)
			return
		var result: Array = await client.completed
		if result[1] != OK or Voices.select(level) != OK:
			quit(1)
			return
		for track in ["opening", "hiding", "falling"]:
			var stream := load(Voices.track(track)) as AudioStreamOggVorbis
			if not stream or stream.get_length() <= 0.0:
				quit(1)
				return
		print("Verified voices ", Voices.Catalog.PACKS[level].locale)
	print("Verified installed ", MANAGER.available_qualities(), " selected ", MANAGER.selected_quality())
	quit()

func _progress(level: int, received: int, total: int) -> void:
	print(level, " ", received, "/", total)
	if interrupt and received == 16777216:
		client.cancel()
