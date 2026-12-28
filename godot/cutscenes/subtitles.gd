extends "res://dialogue/caption.gd"

const Director := preload("res://cutscenes/cutscene_player.gd")
## Start frames from the 30 Hz demo game tracks. Cap each cue at the next line.

const CUES := [
	[[567, "d0996476"], [661, "d09963f6"], [1114, "d09963f7"]],
	[[340, "a35d756b"], [439, "a35d7568"], [591, "a35d7569"], [737, "a35d756f"]],
]
var director: Director
var lines: Array


func start(index: int, player: Director, prefs: Dictionary) -> void:
	director = player
	lines = CUES[index]
	setup(prefs, 90)


func _process(_delta: float) -> void:
	var frame := director.elapsed * 30.0
	var key := ""
	for cue in lines:
		if frame >= cue[0] and frame < cue[0] + 138:
			key = "castle_" + cue[1]
	show_line(key)
