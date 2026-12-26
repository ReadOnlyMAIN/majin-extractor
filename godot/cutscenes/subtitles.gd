extends CanvasLayer

const Director := preload("res://cutscenes/cutscene_player.gd")
## Start frames from the 30 Hz demo game tracks. Cap each cue at the next line.

const CUES := [
	[[567, "d0996476"], [661, "d09963f6"], [1114, "d09963f7"]],
	[[340, "a35d756b"], [439, "a35d7568"], [591, "a35d7569"], [737, "a35d756f"]],
]
var director: Director
var lines: Array
var caption := Label.new()


func start(index: int, player: Director, prefs: Dictionary) -> void:
	layer = 90
	director = player
	lines = CUES[index]
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0,0,0,[0.0,0.6,1.0][prefs.background])
	style.set_content_margin_all(8)
	caption.add_theme_stylebox_override("normal", style)
	caption.add_theme_font_size_override("font_size", [19,24,30][prefs.subtitle_size])
	caption.add_theme_constant_override("outline_size", 5)
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(caption)
	caption.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	caption.anchor_left = 0.1
	caption.anchor_right = 0.9
	caption.offset_left = 0
	caption.offset_right = 0
	caption.offset_bottom = -68
	caption.offset_top = -68
	caption.grow_vertical = Control.GROW_DIRECTION_BEGIN
	caption.hide()


func _process(_delta: float) -> void:
	var frame := director.elapsed * 30.0
	var key := ""
	for cue in lines:
		if frame >= cue[0] and frame < cue[0] + 138:
			key = "castle_" + cue[1]
	caption.visible = not key.is_empty()
	if caption.text != key:
		caption.text = key
