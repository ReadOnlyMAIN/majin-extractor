extends Node3D
## The talking rats and the breaking floor of map 513, in map coordinates.

const TalkingAnimal := preload("res://dialogue/talking_animal.gd")
const RAT := preload("res://original_files/decoded/gimmick/gim650/gim650.glb")
const DEBRIS := preload("res://original_files/decoded/gimmick/gim535/gim535.glb")
const CLIPS := preload("res://cutscenes/rat_talk.res")
## map0513/placer, type 650: placement and the gim650 script it runs. The script
## names the TEXT_animal lines.
const TALKS := [
	{
		"position": Vector3(-88.5466, -0.8269, -56.3653),
		"rotation": Quaternion(0.0, 0.811522, 0.0, 0.584322),
		"lines": ["animal_612", "animal_613", "animal_614"],
		"voices": ["voice3012", "voice3013", "voice3014"],
	},
	{
		"position": Vector3(-77.4005, -3.4529, -41.0607),
		"rotation": Quaternion(0.0, 0.781585, 0.0, -0.623799),
		"lines": ["animal_624", "animal_625", "animal_626"],
		"voices": ["voice3024", "voice3025", "voice3026"],
	},
]
## map0513/gimmick.
const DEBRIS_POSITION := Vector3(-30.0657, -3.6878, -42.0021)
const MOUTH_HEIGHT := 0.15

var hero: CharacterBody3D
var debris: Node3D


func _ready() -> void:
	debris = DEBRIS.instantiate()
	add_child(debris)
	debris.position = DEBRIS_POSITION
	for clip in [&"segment_0", &"segment_2"]:
		CLIPS.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	for talk in TALKS:
		var rat := RAT.instantiate() as Node3D
		add_child(rat)
		rat.position = talk.position
		rat.quaternion = (talk.rotation as Quaternion).normalized()
		var animation := AnimationPlayer.new()
		animation.name = "Idle"
		rat.add_child(animation)
		animation.add_animation_library(&"", CLIPS)
		animation.play(&"segment_0")
		var speech := TalkingAnimal.new()
		speech.name = "Speech"
		speech.hero = hero
		speech.lines = PackedStringArray(talk.lines)
		speech.voices = PackedStringArray(talk.voices)
		speech.animation_player = animation
		speech.idle_animation = &"segment_0"
		speech.talk_animation = &"segment_2"
		rat.add_child(speech)
		speech.position = Vector3.UP * MOUTH_HEIGHT
