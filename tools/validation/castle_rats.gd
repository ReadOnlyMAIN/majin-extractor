extends SceneTree
## Run against the installed castle with a disposable profile: walk up to both rats,
## listen, walk away and check that a cut-off rat stays silent. Pass a folder to save stills.

var _stills := ""


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if not args.is_empty():
		_stills = args[0]
	var castle := (load("res://levels/castle_opening/castle_opening.tscn") as PackedScene).instantiate()
	root.add_child(castle)
	await process_frame
	var manager = castle.get_node("Cutscenes")
	var preferences := root.get_node("GamePreferences")
	preferences.settings.values.autosave = 0
	preferences.settings.values.subtitles = 1
	var hero := castle.get_node("Player") as CharacterBody3D
	manager._map.get_child(-1)._finish(true)
	manager.set_physics_process(false)
	var speeches: Array = manager._rats.find_children("Speech", "", true, false)
	assert(speeches.size() == manager._rats.TALKS.size())
	for i in speeches.size():
		var speech: Node3D = speeches[i]
		var talk: Dictionary = manager._rats.TALKS[i]
		var rat: Node3D = speech.get_parent()
		var voiced: bool = not talk.voices.is_empty()
		var near := rat.global_position + rat.global_basis.z * 1.2 + Vector3.UP * 0.2
		var far: Vector3 = near + Vector3.UP * (speech.stop_radius + 4.0)
		var ended: Array[bool] = []
		speech.finished.connect(func(interrupted: bool) -> void: ended.append(interrupted))

		# Coming near starts the speech without taking the controls or the camera.
		await _place(hero, near)
		var camera := root.get_camera_3d()
		assert(speech.is_speaking() and speech._line == 0, "Rat %d is silent" % i)
		assert(hero.can_process() and hero.get_node("HUD").visible)
		assert(speech._caption.caption.visible and speech._caption.caption.text == talk.lines[0])
		assert(speech.tr(talk.lines[0]) != talk.lines[0], "Missing translation")
		assert(speech._voice.playing == voiced)
		assert(not voiced or speech._voice.stream.get_length() > 1.0)
		assert(speech._voice.global_position.distance_to(rat.global_position) < 0.5)
		assert((rat.get_node("Idle") as AnimationPlayer).current_animation == "segment_2")
		await _still("rat%d" % i)

		# The next line follows by itself.
		var limit := Time.get_ticks_msec() + 20000
		while speech._line == 0 and Time.get_ticks_msec() < limit:
			await _place(hero, near)
		assert(speech._line == 1 and speech._caption.caption.text == talk.lines[1])
		assert(speech._voice.playing == voiced and root.get_camera_3d() == camera)

		# Walking away fades the voice and the subtitle out in about a second.
		var volume: float = speech._voice.volume_linear
		var left := Time.get_ticks_msec()
		await _place(hero, far)
		await create_timer(0.3).timeout
		assert(speech.is_speaking() and speech._caption.caption.modulate.a < 1.0)
		assert(not voiced or speech._voice.volume_linear < volume)
		while speech.is_speaking() and Time.get_ticks_msec() < left + 3000:
			await _place(hero, far)
		var faded := (Time.get_ticks_msec() - left) / 1000.0
		assert(not speech.is_speaking() and faded > 0.8 and faded < 1.5, "Faded in %.2f s" % faded)
		assert(not speech._voice.playing and not speech._caption.caption.visible)
		assert(ended == [true])

		# A speech that was cut off is never said again.
		await _place(hero, near)
		assert(not speech.is_speaking() and not speech._voice.playing)
		speech.start()
		assert(not speech.is_speaking())

		# Heard to the end, it repeats only after the hero has left.
		speech._silenced = false
		await _place(hero, far)
		await _place(hero, near)
		assert(speech.is_speaking() and speech._line == 0 and speech._caption.caption.modulate.a == 1.0)
		var limit_end := Time.get_ticks_msec() + 60000
		while speech.is_speaking() and Time.get_ticks_msec() < limit_end:
			await _place(hero, near)
		assert(ended == [true, false])
		await _place(hero, near)
		assert(not speech.is_speaking())

		# A demo takes the hero over: the rat stops at once, for good.
		await _place(hero, far)
		await _place(hero, near)
		assert(speech.is_speaking())
		hero.hide()
		await physics_frame
		await physics_frame
		assert(not speech.is_speaking() and not speech._voice.playing)
		hero.show()
		await _place(hero, far)
		await _place(hero, near)
		assert(not speech.is_speaking())
		print("Passed rat ", i, " (faded in %.2f s)" % faded)
	quit()


## The hero keeps falling under gravity, so pin it back on every call.
func _place(hero: CharacterBody3D, position: Vector3) -> void:
	hero.global_position = position
	hero.velocity = Vector3.ZERO
	await physics_frame
	await physics_frame
	await process_frame


func _still(name: String) -> void:
	if _stills.is_empty():
		return
	await create_timer(0.3).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(_stills.path_join(name + ".png"))
