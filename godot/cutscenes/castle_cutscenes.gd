extends Node
## Map-local staging, in the same coordinate system as the castle geometry.

const Player := preload("res://cutscenes/cutscene_player.gd")
const HERO := preload("res://original_files/decoded/chara/chr101/chr101.glb")
const GUARD := preload("res://original_files/decoded/chara/chr300/chr300.glb")
const SCENES := [
	preload("res://cutscenes/opening.res"),
	preload("res://cutscenes/hiding.res"),
	preload("res://cutscenes/falling.res"),
]
# Approximate approach zones based on each scene's first hero placement.
const ENTRANCES := [Vector3.ZERO, Vector3(-90.44, -3.35, -44.44), Vector3(-34.06, -3.65, -42.30)]

@onready var _hero: CharacterBody3D = $"../Player"
@onready var _map: Node3D = $"../Map513"
var _next := 0
var _audio := preload("res://cutscenes/castle_audio.gd").new()


func _ready() -> void:
	add_child(_audio)
	_start()


func _physics_process(_delta: float) -> void:
	if _map.to_local(_hero.global_position).distance_squared_to(ENTRANCES[_next]) < 16.0:
		_start()


func _start() -> void:
	set_physics_process(false)
	var actors: Array[PackedScene] = [HERO]
	for i in [0, 2, 3][_next]:
		actors.append(GUARD)
	var director := Player.new()
	_map.add_child(director)
	_hero.process_mode = PROCESS_MODE_DISABLED
	_hero.hide()
	_hero.get_node("HUD").hide()
	director.finished.connect(_resume, CONNECT_ONE_SHOT)
	director.play(SCENES[_next], actors)
	var rig := director.get_node("Actor0/Skeleton3D") as Skeleton3D
	_hero.get_node("chr1").attach_player_physics(rig, director._animation)
	_audio.play_demo(_next)


func _resume(_skipped: bool) -> void:
	_audio.resume_level()
	if _next == 1:
		_hero.global_position = _map.to_global(Vector3(-77.12, -3.44, -40.94))
	_hero.velocity = Vector3.ZERO
	_hero.process_mode = PROCESS_MODE_INHERIT
	_hero.show()
	_hero.get_node("HUD").show()
	_next += 1
	set_physics_process(_next < SCENES.size())
