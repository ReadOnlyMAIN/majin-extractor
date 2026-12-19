extends Node2D

var _targets: Array[Node2D] = []
var _tracks: Array[PackedFloat32Array] = []
var _frame := 0
var _remaining := 0.0


func _ready() -> void:
	for node in find_children("*", "Node2D", true, false):
		if node.has_meta("track"):
			_targets.append(node)
			_tracks.append(get_meta(node.get_meta("track")))
	_advance()


func _process(delta: float) -> void:
	_remaining += delta * 30.0
	if _remaining >= 1.0:
		var steps := int(_remaining)
		_remaining -= steps
		_frame += steps
		_advance()


func _advance() -> void:
	for i in _targets.size():
		var track := _tracks[i]
		var offset := (_frame * 7) % track.size()
		var target := _targets[i]
		var opacity := track[offset + 6]
		target.visible = opacity > 0.0
		if target.visible:
			target.transform = Transform2D(
				Vector2(track[offset], track[offset + 1]),
				Vector2(track[offset + 2], track[offset + 3]),
				Vector2(track[offset + 4], track[offset + 5])
			)
			target.modulate.a = opacity
