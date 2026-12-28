extends Node
## Map-local staging, in the same coordinate system as the castle geometry.

const Checkpoint := preload("res://cutscenes/checkpoint.gd")
const Player := preload("res://cutscenes/cutscene_player.gd")
const Rats := preload("res://cutscenes/castle_rats.gd")
const HERO := preload("res://original_files/decoded/chara/chr101/chr101.glb")
const GUARD := preload("res://original_files/decoded/chara/chr300/chr300.glb")
const HERO_WEAPON := preload("res://original_files/decoded/chara/chr980/chr980.glb")
const DEBRIS := preload("res://original_files/decoded/gimmick/gim535/gim535.glb")
const RAT := preload("res://original_files/decoded/gimmick/gim649/gim649.glb")
const GUARD_WEAPON := preload("res://original_files/decoded/chara/chr910/chr910.glb")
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
var _rats := Rats.new()
@onready var _audio := preload("res://cutscenes/castle_audio.gd").new()


func _ready() -> void:
	add_child(_audio)
	_rats.hero = _hero
	_map.add_child(_rats)
	# The gameplay animation rig is hidden. Keep its attachment on the visible body.
	var grip := BoneAttachment3D.new()
	grip.name = "RightGrip"
	_hero.add_child(grip)
	grip.use_external_skeleton = true
	grip.external_skeleton = grip.get_path_to(_hero.get_node("chr1/AnimationRig/Skeleton3D"))
	grip.bone_name = "bone_250"
	grip.add_child(HERO_WEAPON.instantiate())
	if get_tree().has_meta("resume_castle"):
		get_tree().remove_meta("resume_castle")
		var saved := Checkpoint.read()
		if not saved.is_empty():
			_next = saved.next
			_hero.global_transform = saved.pose
			_audio.resume_level()
			set_physics_process(_next < SCENES.size())
			return
	_start()


func _physics_process(_delta: float) -> void:
	if _map.to_local(_hero.global_position).distance_squared_to(ENTRANCES[_next]) < 16.0:
		_start()


func _start() -> void:
	set_physics_process(false)
	# The falling demo plays its own copy of the floor.
	if _next == 2:
		_rats.debris.hide()
	var actors: Array[PackedScene] = [HERO]
	var guards: int = [0, 2, 3][_next]
	for i in guards:
		actors.append(GUARD)
	# Gimmick actors follow the characters, in demo order.
	if _next == 2:
		actors.append(DEBRIS)
	if _next != 1:
		actors.append(RAT)
	var director := Player.new()
	_map.add_child(director)
	_hero.process_mode = PROCESS_MODE_DISABLED
	_hero.hide()
	_hero.get_node("HUD").hide()
	director.finished.connect(_resume, CONNECT_ONE_SHOT)
	director.play(SCENES[_next], actors, _audio._demo)
	var rig := director.get_node("Actor0/Skeleton3D") as Skeleton3D
	_hero.get_node("chr1").attach_player_physics(rig, director._animation)
	var weapon := HERO_WEAPON.instantiate() as Node3D
	_attach(rig, "bone_250", weapon)
	for i in range(1, guards + 1):
		var guard := director.get_node("Actor%d/Skeleton3D" % i) as Skeleton3D
		_attach(guard, "bone_250", GUARD_WEAPON.instantiate())
		var tentacles = guard.get_node("ModTentacle")
		tentacles.player = director._animation
		tentacles.opposite_shoulder = guard.find_bone("bone_041")
		tentacles.clips = {}
		for shot in SCENES[_next].get_animation_list():
			tentacles.clips[shot] = []
		tentacles.phase_seed = i - 1
		tentacles.reset_motion()
	if _next == 2:
		director.shot_started.connect(_transfer_weapon.bind(weapon, director.get_node("Actor1/Skeleton3D")))
	_audio.play_demo(_next)
	if _next < 2 and _audio._settings.values.subtitles:
		var subtitles := preload("res://cutscenes/subtitles.gd").new()
		director.add_child(subtitles)
		subtitles.start(_next, director, _audio._settings.values)


func _attach(rig: Skeleton3D, bone: String, weapon: Node3D) -> void:
	var socket := BoneAttachment3D.new()
	socket.name = "RightGrip" if bone == "bone_250" else "EmbeddedWeapon"
	socket.bone_name = bone
	rig.add_child(socket)
	if weapon.get_parent():
		weapon.reparent(socket, false)
	else:
		socket.add_child(weapon)


func _transfer_weapon(shot: int, weapon: Node3D, guard: Skeleton3D) -> void:
	# demo52000_event at frame 935. The translation is in weapon-local centimeters.
	if shot < 18 or weapon.get_parent().get_parent() == guard:
		return
	_attach(guard, "bone_002", weapon)
	var angles := Vector3(-56.788634, -64.276842, -28.68984) * (PI / 180.0)
	weapon.transform = Transform3D(Basis.from_euler(angles, EULER_ORDER_ZYX), Vector3.ZERO).translated_local(
		Vector3(-0.781772, 5.346977, 32.135039) * 0.01)


func _resume(_skipped: bool) -> void:
	_rats.debris.show()
	_audio.resume_level()
	if _next == 1:
		_hero.global_position = _map.to_global(Vector3(-77.12, -3.44, -40.94))
	_hero.velocity = Vector3.ZERO
	_hero.process_mode = PROCESS_MODE_INHERIT
	_hero.show()
	_hero.get_node("HUD").show()
	_next += 1
	if _audio._settings.values.autosave:
		Checkpoint.write(_next, _hero.global_transform)
	set_physics_process(_next < SCENES.size())
