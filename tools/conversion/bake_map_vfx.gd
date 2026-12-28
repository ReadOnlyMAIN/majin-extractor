extends SceneTree
## Offline conversion only. The game loads native resources without a parser.

var destination: String
const FLAGS := ResourceSaver.FLAG_COMPRESS


func save_asset(asset: Resource, filename: String) -> void:
	var result := ResourceSaver.save(asset, destination + filename, FLAGS)
	if result != OK:
		push_error("Cannot save " + filename)
		quit(1)


func bake_mesh(model: Dictionary, alternate: Array) -> ArrayMesh:
	var vertices := PackedVector3Array()
	var colors := PackedColorArray()
	var uvs := PackedVector2Array()
	var morph := PackedFloat32Array()
	for v in model.vertices:
		vertices.append(Vector3(v[0], v[1], v[2]) * 0.01)
		colors.append(Color8(v[3], v[4], v[5], v[6]))
		uvs.append(Vector2(v[7], v[8]))
	if not alternate.is_empty():
		for v in alternate:
			morph.append_array(PackedFloat32Array([v[0] * 0.01, v[1] * 0.01, v[2] * 0.01]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array(model.indices)
	# Smooth normals for the highlights, summed over the faces of each vertex.
	var normals := PackedVector3Array()
	normals.resize(vertices.size())
	for i in range(0, model.indices.size(), 3):
		var a := int(model.indices[i])
		var b := int(model.indices[i + 1])
		var c := int(model.indices[i + 2])
		var face := (vertices[c] - vertices[a]).cross(vertices[b] - vertices[a])
		for corner: int in [a, b, c]:
			normals[corner] += face
	for i in normals.size():
		normals[i] = normals[i].normalized() if normals[i].length_squared() > 0.0 else Vector3.BACK
	arrays[Mesh.ARRAY_NORMAL] = normals
	var flags := 0
	if not morph.is_empty():
		arrays[Mesh.ARRAY_CUSTOM0] = morph
		flags = Mesh.ARRAY_CUSTOM_RGB_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, flags)
	return mesh


func bake_quad(corners: Array) -> ArrayMesh:
	var vertices := PackedVector3Array()
	for i in 4:
		vertices.append(Vector3(corners[3 * i], corners[3 * i + 1], corners[3 * i + 2]) * 0.01)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	# Source corners run from bottom left, counterclockwise.
	arrays[Mesh.ARRAY_TEX_UV] = PackedVector2Array([Vector2(0, 1), Vector2(1, 1), Vector2(1, 0), Vector2(0, 0)])
	arrays[Mesh.ARRAY_INDEX] = PackedInt32Array([0, 1, 2, 0, 2, 3])
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


func _initialize() -> void:
	var job: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://job.json"))
	destination = job.destination
	var tracks := Image.create_empty(int(job.width), job.rows.size() * 6, false, Image.FORMAT_RGBAH)
	for row in job.rows.size():
		var keys: Array = job.rows[row]
		for frame in keys.size():
			var k: Array = keys[frame]
			tracks.set_pixel(frame, 6 * row, Color8(k[0], k[1], k[2], k[3]))
			for channel in range(1, 6):
				var i := channel * 4
				tracks.set_pixel(frame, 6 * row + channel, Color(k[i], k[i+1], k[i+2], k[i+3]))
	save_asset(ImageTexture.create_from_image(tracks), "tracks.res")
	for key in job.textures:
		var image := Image.load_from_file(job.source + "/" + str(int(key)) + ".png")
		image.generate_mipmaps()
		save_asset(ImageTexture.create_from_image(image), "texture_%d.res" % key)
	for index in job.quads.size():
		save_asset(bake_quad(job.quads[index]), "quad_%d.res" % index)
	for key in job.used_models:
		var alternate: Array = []
		if job.morph_pairs.has(key):
			alternate = job.models[str(int(job.morph_pairs[key]))].vertices
		save_asset(bake_mesh(job.models[key], alternate), "mesh_%s.res" % key)
	quit()
