extends SceneTree
## Convert a PS3 map collision mesh to a static Godot shape in meters.

const WATER_FLAG := 0x40000000

func _init() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		push_error("Expected a CGB input path and an output .res path.")
		quit(1)
		return
	var file := FileAccess.open(args[0], FileAccess.READ)
	if not file or file.get_length() < 0x90 or file.get_buffer(4) != PackedByteArray([0, 99, 103, 98]):
		push_error("Invalid CGB file: " + args[0])
		quit(1)
		return
	file.big_endian = true
	file.seek(0x80)
	var count := file.get_32()
	var start := 0x80 + file.get_32()
	var indices := file.get_32()
	var offset := 0x80 + file.get_32()
	var flag_count := file.get_32()
	var flags_offset := 0x80 + file.get_32()
	if (count == 0 or indices == 0 or indices % 3 != 0
			or start + count * 16 > file.get_length() or offset + indices * 4 > file.get_length()
			or flag_count != indices / 3 or flags_offset + flag_count * 4 > file.get_length()):
		push_error("Invalid CGB geometry ranges.")
		quit(1)
		return
	var vertices := PackedVector3Array()
	file.seek(start)
	for i in count:
		var point := Vector3(file.get_float(), file.get_float(), file.get_float())
		if not point.is_finite():
			push_error("Non-finite CGB vertex.")
			quit(1)
			return
		vertices.append(point)
		file.get_float() # Padding.
	var faces := PackedVector3Array()
	for triangle in flag_count:
		file.seek(flags_offset + triangle * 4)
		# Water surfaces are volumes the characters walk into, not floors.
		if file.get_32() & WATER_FLAG:
			continue
		file.seek(offset + triangle * 12)
		for corner in 3:
			var index := file.get_32()
			if index >= count:
				push_error("Invalid CGB triangle index.")
				quit(1)
				return
			faces.append(vertices[index])
	var shape := ConcavePolygonShape3D.new()
	shape.backface_collision = true
	shape.set_faces(faces)
	quit(ResourceSaver.save(shape, args[1], ResourceSaver.FLAG_COMPRESS))
