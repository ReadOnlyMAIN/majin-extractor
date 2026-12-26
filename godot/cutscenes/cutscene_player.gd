extends Node3D
## Play an ordered library of shots with one hold gesture across camera cuts.

signal shot_started(index: int)
signal finished(skipped: bool)

@export_range(0.25, 3.0) var hold_seconds := 1.0

var _animation: AnimationPlayer
var _camera: Camera3D
var _previous_camera: Camera3D
var _overlay: CanvasLayer
var _bar: ProgressBar
var elapsed := 0.0
var _soundtrack: AudioStreamPlayer
var _latency := 0.0
var _shots: PackedStringArray
var _ends := PackedInt32Array()
var _rigs: Array[Skeleton3D] = []
var _index := -1
var _held := 0.0
var _source := -2


func _ready() -> void:
	set_process(false)
	set_process_input(false)
	Input.joy_connection_changed.connect(_on_joy_connection_changed)
	_camera = Camera3D.new()
	_camera.name = "Camera"
	_camera.near = 0.03
	add_child(_camera)
	_animation = AnimationPlayer.new()
	add_child(_animation)
	_animation.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	_overlay = CanvasLayer.new()
	_overlay.layer = 100
	add_child(_overlay)
	_bar = ProgressBar.new()
	_bar.show_percentage = false
	_bar.max_value = 1.0
	_bar.step = 0.001
	_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.add_child(_bar)
	_bar.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_bar.offset_left = -228
	_bar.offset_right = -36
	_bar.offset_top = -48
	_bar.offset_bottom = -38
	_overlay.hide()


func play(library: AnimationLibrary, actors: Array[PackedScene], soundtrack: AudioStreamPlayer = null) -> void:
	if _animation.has_animation_library(&"") or library.get_animation_list().is_empty():
		return
	_previous_camera = get_viewport().get_camera_3d()
	for i in actors.size():
		var actor := actors[i].instantiate()
		actor.name = "Actor%d" % i
		add_child(actor)
		var rig := actor.get_node_or_null("Skeleton3D") as Skeleton3D
		if rig:
			rig.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL
			_rigs.append(rig)
	_animation.add_animation_library(&"", library)
	_soundtrack = soundtrack
	_latency = AudioServer.get_output_latency()
	_shots = library.get_animation_list()
	# The baker sets length to the last key time. Each shot includes frame zero.
	var frames := 0
	for shot in _shots:
		frames += roundi(library.get_animation(shot).length * 30.0) + 1
		_ends.append(frames)
	_present(0.0)
	_camera.make_current()
	set_process(true)
	set_process_input(true)


func _present(seconds: float) -> void:
	var previous := elapsed
	elapsed = maxf(elapsed, seconds)
	var frame := elapsed * 30.0
	if frame >= _ends[-1]:
		_finish(false)
		return
	var index := maxi(_index, 0)
	while frame >= _ends[index]:
		index += 1
	var changed := index != _index
	if changed:
		_index = index
		_animation.play(_shots[index])
	var start := _ends[index - 1] if index > 0 else 0
	_animation.seek(minf((frame - start) / 30.0, _animation.current_animation_length), true)
	if changed:
		shot_started.emit(index)
	# Audio can repeat a timestamp or advance by several render frames.
	# Never integrate the previous shot's time against the new pose.
	var step := elapsed - maxf(previous, start / 30.0)
	for rig in _rigs:
		rig.advance(step)


func _input(event: InputEvent) -> void:
	var source := -2
	if event is InputEventKey and event.keycode == KEY_ESCAPE:
		source = -1
	elif event is InputEventJoypadButton and event.button_index == JOY_BUTTON_B:
		source = event.device
	else:
		return
	get_viewport().set_input_as_handled()
	if event.is_pressed() and not event.is_echo() and _source == -2:
		_source = source
		_overlay.show()
	elif not event.is_pressed() and _source == source:
		_reset_hold()


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT and _source != -2:
		_reset_hold()


func _on_joy_connection_changed(device: int, connected: bool) -> void:
	if not connected and device == _source:
		_reset_hold()


func _process(delta: float) -> void:
	if _soundtrack and _soundtrack.playing:
		var mixed := _soundtrack.get_playback_position() + AudioServer.get_time_since_last_mix()
		_present(mixed - _latency)
	else:
		_present(elapsed + delta)
	if _source == -2:
		return
	_held += delta
	_bar.value = _held / hold_seconds
	if _held >= hold_seconds:
		_finish(true)


func _reset_hold() -> void:
	_source = -2
	_held = 0.0
	_bar.value = 0.0
	_overlay.hide()


func _finish(skipped: bool) -> void:
	set_process(false)
	set_process_input(false)
	_reset_hold()
	_animation.stop()
	if is_instance_valid(_previous_camera):
		_previous_camera.make_current()
	finished.emit(skipped)
	queue_free()
