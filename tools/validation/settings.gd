extends SceneTree
## Use a disposable profile. Pass a directory to capture the real menu and castle.

const Settings := preload("res://main_menu/menu_settings.gd")
const Checkpoint := preload("res://cutscenes/checkpoint.gd")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if FileAccess.file_exists(Settings.PATH) or Checkpoint.available():
		quit(1)
		return
	var menu := preload("res://main_menu/main_menu.tscn").instantiate()
	root.add_child(menu)
	menu._show_page("main")
	menu._choose(2)
	var panel = menu.options
	var prefs = menu.settings
	prefs.language = "fr"
	prefs._apply_language()
	panel.build()
	await process_frame
	await capture("graphics")
	panel.move(12)
	assert(panel.selected == 13)
	panel.adjust(13, 1)
	assert(prefs.values.blur and prefs.values.quality == 4)
	panel.adjust(14, 1)
	assert(menu.page == "packs")
	menu._back()
	assert(menu.page == "options" and panel.selected == 14)
	panel.choose(7)
	panel.adjust(1, 1)
	assert(menu.page == "voices")
	assert(menu.content.entries.size() == menu.Voices.levels().size())
	menu._back()
	assert(menu.page == "options")
	for i in panel.GROUPS.size():
		panel.choose(i)
		for j in panel.rows().size():
			var row: Array = panel.rows()[j]
			if row[2].is_empty() or row[0] in ["resolution", "mode"]:
				continue
			panel.adjust(j, 1)
			assert(Settings.new().values == prefs.values)
			await process_frame
		panel.reset_group()
		assert(Settings.new().values == prefs.values)
	panel.choose(4)
	panel.adjust(0, -1)
	assert(root.scaling_3d_scale < 0.9 and not root.use_taa)
	panel.reset_group()
	panel.adjust(13, 1)
	panel.adjust(12, 1)
	panel.choose(1)
	panel.adjust(0, 1)
	var button := InputEventJoypadButton.new()
	button.button_index = JOY_BUTTON_B
	assert(button.is_action("game_jump"))
	panel.reset_group()
	assert(button.is_action("game_sprint"))
	panel.choose(7)
	prefs.language = "fr"
	prefs._apply_language()
	prefs.save()
	panel.close()
	assert(menu.page == "main")
	menu.queue_free()
	await process_frame
	var scene := load("res://levels/castle_opening/castle_opening.tscn") as PackedScene
	var castle := scene.instantiate()
	root.add_child(castle)
	await process_frame
	await physics_frame
	var manager = castle.get_node("Cutscenes")
	var director = manager._map.get_child(-1)
	var captions = director.get_child(-1)
	assert(captions is CanvasLayer and captions.has_method("start"))
	manager._audio._demo.seek(19.2)
	await create_timer(0.25).timeout
	assert(captions.caption.visible)
	assert(captions.caption.size.x > 0 and captions.caption.size.x <= 920)
	assert(captions.caption.size.y > 0 and captions.caption.size.y < 180)
	assert(captions.caption.text == "castle_d0996476")
	await capture("captions")
	director._finish(true)
	await process_frame
	assert(Checkpoint.read().next == 1)
	await capture("hud")
	castle.queue_free()
	await process_frame
	set_meta("resume_castle",true)
	castle = scene.instantiate()
	root.add_child(castle)
	await process_frame
	assert(castle.get_node("Cutscenes")._next == 1 and castle.get_node("Player").visible)
	castle.queue_free()
	await create_timer(0.4).timeout
	print("Settings, downloads navigation, controls, subtitles and resume passed")
	quit()


func capture(file: String) -> void:
	var args := OS.get_cmdline_user_args()
	if not args.is_empty():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(args[0].path_join(file + ".png"))
