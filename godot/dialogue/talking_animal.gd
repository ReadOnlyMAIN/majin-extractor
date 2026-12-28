extends Node3D
## Ambient speech of an animal. It starts when the hero comes near, never blocks the
## gameplay and fades out when the hero walks away.
##
## Add it as a child of the animal, at mouth height, then set hero and lines.

signal started
signal finished(interrupted: bool)

const Caption := preload("res://dialogue/caption.gd")
const Voices := preload("res://language_packs/voice_packs.gd")
## Below the pause menu.
const CAPTION_LAYER := 40

## Translation keys, said in this order.
@export var lines: PackedStringArray
## Voice track of each line, see voice_packs.gd. A line without one is only subtitled.
@export var voices: PackedStringArray
@export var trigger_radius := 3.5
## Farther than this, the speech fades out and the animal stays silent.
@export var stop_radius := 12.0
@export var fade_time := 1.0
@export var line_gap := 0.35
## Characters per second granted to read a line that has no voice.
@export var reading_speed := 15.0
@export var animation_player: AnimationPlayer
@export var idle_animation: StringName
@export var talk_animation: StringName

var hero: Node3D

## Only one animal speaks at a time.
static var _speaker: Node

var _voice := AudioStreamPlayer3D.new()
var _caption := Caption.new()
var _line := -1
## Time left before the next line. Infinite while the voice plays.
var _wait := 0.0
var _fading := false
var _level := 1.0
var _armed := true
## A speech that was cut off is never said again.
var _silenced := false


func _ready() -> void:
	_voice.name = "Voice"
	# Heard from the camera, a few metres behind the hero: soft next to the animal
	# (about -8 dB) and faint at stop_radius (about -27 dB).
	_voice.unit_size = 2.0
	_voice.max_distance = 25.0
	# The animal is speaking: keep its voice clear, without the distance filter.
	_voice.attenuation_filter_cutoff_hz = 20500.0
	# The project halves the panning by default. Restore it to place the speaker.
	_voice.panning_strength = 2.0
	add_child(_voice)
	_voice.finished.connect(_on_voice_finished)
	add_child(_caption)
	var preferences := get_node("/root/GamePreferences")
	_caption.setup(preferences.settings.values, CAPTION_LAYER)
	preferences.applied.connect(_apply_preferences.unbind(1))


func _exit_tree() -> void:
	if _speaker == self:
		_speaker = null


func is_speaking() -> bool:
	return _line >= 0


func start() -> void:
	if _silenced or is_speaking() or lines.is_empty():
		return
	if is_instance_valid(_speaker) and _speaker != self and _speaker.is_speaking():
		if not _speaker._fading:
			return
		_speaker.stop()
	_speaker = self
	_armed = false
	_level = 1.0
	_caption.caption.modulate.a = 1.0
	_play_animation(talk_animation)
	started.emit()
	_say(0)


## Cut the speech at once. The animal then stays silent.
func stop() -> void:
	if is_speaking():
		_end(true)


func _physics_process(_delta: float) -> void:
	if not is_instance_valid(hero):
		return
	# Demos disable and hide the hero.
	if not hero.can_process() or not hero.is_visible_in_tree():
		stop()
		return
	var distance := global_position.distance_to(hero.global_position)
	if distance > stop_radius:
		_armed = true
		_fading = is_speaking()
	elif distance <= trigger_radius and _armed:
		start()


func _process(delta: float) -> void:
	if not is_speaking():
		return
	if _fading:
		_level = move_toward(_level, 0.0, delta / maxf(fade_time, 0.01))
		_apply_volume()
		_caption.caption.modulate.a = _level
		if _level <= 0.0:
			_end(true)
		return
	_wait -= delta
	if _wait <= 0.0:
		_say(_line + 1)


func _say(index: int) -> void:
	if index >= lines.size():
		_end(false)
		return
	_line = index
	var preferences: Dictionary = get_node("/root/GamePreferences").settings.values
	_caption.apply_style(preferences)
	var stream: AudioStream
	if index < voices.size() and not voices[index].is_empty():
		var path := Voices.track(voices[index])
		if ResourceLoader.exists(path):
			stream = load(path)
		else:
			push_warning("Missing voice track: " + path)
	if stream:
		_wait = INF
		_voice.stream = stream
		_apply_volume()
		_voice.play()
	else:
		_wait = maxf(tr(lines[index]).length() / reading_speed, 2.0) + line_gap
	_caption.show_line(lines[index] if preferences.subtitles else "")


func _on_voice_finished() -> void:
	_caption.show_line("")
	_wait = line_gap


func _end(interrupted: bool) -> void:
	_line = -1
	_fading = false
	_voice.stop()
	_voice.stream = null
	_caption.show_line("")
	_play_animation(idle_animation)
	_silenced = interrupted
	finished.emit(interrupted)


func _apply_volume() -> void:
	var settings = get_node("/root/GamePreferences").settings
	_voice.volume_linear = db_to_linear(settings.volume("voices")) * _level


func _apply_preferences() -> void:
	var preferences: Dictionary = get_node("/root/GamePreferences").settings.values
	_apply_volume()
	_caption.apply_style(preferences)
	if is_speaking():
		var audible := _voice.stream == null or is_inf(_wait)
		_caption.show_line(lines[_line] if preferences.subtitles and audible else "")


func _play_animation(animation: StringName) -> void:
	if animation_player and animation_player.has_animation(animation):
		animation_player.play(animation, 0.2)
