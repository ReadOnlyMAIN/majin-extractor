extends Node3D
## Play an ordered library of shots with one hold gesture across camera cuts.

signal finished(skipped: bool)

@export_range(0.25, 3.0) var hold_seconds := 1.0

var _animation: AnimationPlayer
var _camera: Camera3D
var _previous_camera: Camera3D
var _overlay: CanvasLayer
var _bar: ProgressBar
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
	_animation.animation_finished.connect(_on_shot_finished)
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


func play(library: AnimationLibrary, actors: Array[PackedScene]) -> void:
	if _animation.has_animation_library(&"") or library.get_animation_list().is_empty():
		return
	_previous_camera = get_viewport().get_camera_3d()
	for i in actors.size():
		var actor := actors[i].instantiate()
		actor.name = "Actor%d" % i
		add_child(actor)
	_animation.add_animation_library(&"", library)
	var shots := library.get_animation_list()
	_animation.play(shots[0])
	for i in range(1, shots.size()):
		_animation.queue(shots[i])
	_animation.advance(0.0)
	_camera.make_current()
	set_process_input(true)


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
		set_process(true)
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
	_held += delta
	_bar.value = _held / hold_seconds
	if _held >= hold_seconds:
		_finish(true)


func _reset_hold() -> void:
	set_process(false)
	_source = -2
	_held = 0.0
	_bar.value = 0.0
	_overlay.hide()


func _on_shot_finished(shot: StringName) -> void:
	if shot == _animation.get_animation_list()[-1]:
		_finish(false)


func _finish(skipped: bool) -> void:
	set_process_input(false)
	_reset_hold()
	_animation.stop()
	if is_instance_valid(_previous_camera):
		_previous_camera.make_current()
	finished.emit(skipped)
	queue_free()
