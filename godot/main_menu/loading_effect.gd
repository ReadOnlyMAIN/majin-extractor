extends Node2D
## Replays the screen-space subset of PS3 effect 1620 at the movie frame rate.

const FPS := 30.0
# Emitter density and spread are fitted to the recording.
const COPIES := {"Halo": 1, "Dust": 4, "Mote": 8, "Sparkle": 2}

# Compensate for differences in texture filtering and bloom at 1080p.
const SIZE_GAIN := {"Halo": 1.04, "Dust": 1.0, "Mote": 1.55, "Sparkle": 1.45}


class Track:
	var colors: PackedColorArray
	var scales: PackedFloat32Array
	var span: Vector2
	var origin: Vector2
	var speed: float
	var spread: float
	var radius: float
	var loop: Vector2i
	var sprites: Array[Sprite2D] = []

	func _init(sprite: Sprite2D, copies: int) -> void:
		colors = sprite.get_meta("colors")
		scales = sprite.get_meta("scales")
		span = sprite.get_meta("span") * SIZE_GAIN[sprite.name] / sprite.region_rect.size
		origin = sprite.position
		speed = sprite.get_meta("speed")
		spread = sprite.get_meta("spread")
		radius = sprite.get_meta("radius")
		loop = sprite.get_meta("loop")
		if sprite.name == &"Sparkle":
			sprite.rotation = PI / 4.0
			sprite.self_modulate = Color(1.35, 1.45, 1.65)
		sprites.append(sprite)
		for i in range(1, copies):
			var copy := sprite.duplicate() as Sprite2D
			sprite.get_parent().add_child(copy)
			sprites.append(copy)

	func advance(tick: int) -> void:
		for i in sprites.size():
			var sprite := sprites[i]
			var frame: int
			if loop.y > loop.x:
				frame = tick if tick < loop.y else loop.x + (tick - loop.x) % (loop.y - loop.x)
			else:
				var period := colors.size() - 1
				var time := tick + roundi(float(period * i) / sprites.size())
				frame = time % period
				var seed_angle := (i + floori(float(time) / period) * 0.73) * 2.4
				var drift := Vector2.LEFT.rotated(0.5 * spread * sin(seed_angle)) * speed
				sprite.position = origin + drift * frame + Vector2(0, -radius * cos(seed_angle))
			sprite.modulate = colors[frame]
			sprite.scale = span * scales[frame]


var _elapsed := 0.0
var _tick := -1
var _tracks: Array[Track] = []


func _ready() -> void:
	for sprite: Sprite2D in get_children():
		sprite.material = material
		_tracks.append(Track.new(sprite, COPIES[sprite.name]))
	_process(0.0)


func _process(delta: float) -> void:
	_elapsed += delta
	var tick := floori(_elapsed * FPS)
	if tick == _tick:
		return
	_tick = tick
	for track in _tracks:
		track.advance(tick)
