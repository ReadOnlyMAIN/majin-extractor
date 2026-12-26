extends Node
## Map 513 uses localized, pre-mixed RTD streams during demos.

const Settings := preload("res://main_menu/menu_settings.gd")
const DIRECTORY := "res://cutscenes/audio/"
const DEMOS := ["opening", "hiding", "falling"]
const Voices := preload("res://language_packs/voice_packs.gd")

var _settings := Settings.new()
var _level: Array[AudioStreamPlayer] = []
var _demo := AudioStreamPlayer.new()


func _ready() -> void:
	add_child(_demo)
	_demo.volume_db = _settings.volume("voices")
	_add_loop("music", _settings.volume("music") - 7.0)
	for index in [0, 1, 2, 3, 12]:
		_add_loop("ambience_%d" % index, _settings.volume("ambience") - (16.0 if index == 12 else 27.0))


func _add_loop(track: String, gain: float) -> void:
	var player := AudioStreamPlayer.new()
	player.stream = load(DIRECTORY + track + ".res")
	player.volume_db = gain
	add_child(player)
	_level.append(player)


func play_demo(index: int) -> void:
	var path := Voices.track(DEMOS[index])
	for player in _level:
		if player.playing:
			player.stream_paused = true
	_demo.stream = load(path)
	_demo.play()


func resume_level() -> void:
	_demo.stop()
	_demo.stream = null
	for player in _level:
		if player.stream_paused:
			player.stream_paused = false
		else:
			player.play()
