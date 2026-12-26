extends SceneTree
## Build data-only PCKs and verify their contents through the runtime decoder.


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 3:
		quit(1)
		return
	var spec: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	if not build(spec, args[0], args[1], args[2]) or not verify(spec, args[2]):
		push_error("Texture pack failed: " + args[2])
		quit(1)
		return
	print("Verified %d WebP textures in %s" % [spec.textures.size(), args[2]])
	quit()


func build(spec: Dictionary, manifest: String, cache: String, output: String) -> bool:
	var pack := PCKPacker.new()
	if pack.pck_start(output) != OK:
		return false
	if pack.add_file(spec.root + "manifest.json", manifest) != OK:
		return false
	for entry in spec.textures:
		var source := cache.path_join(entry.sha256 + ".webp")
		if pack.add_file(spec.root + entry.file, source) != OK:
			return false
	return pack.flush() == OK


func verify(spec: Dictionary, output: String) -> bool:
	if not ProjectSettings.load_resource_pack(output, false):
		return false
	var index: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(spec.root + "manifest.json"))
	if index != spec:
		return false
	for entry in index.textures:
		var path: String = index.root + entry.file
		if FileAccess.get_sha256(path) != entry.sha256:
			push_error(path)
			return false
		var image := Image.new()
		if image.load_webp_from_buffer(FileAccess.get_file_as_bytes(path)) != OK:
			push_error(path)
			return false
		if image.get_size() != Vector2i(int(entry.width), int(entry.height)):
			return false
		if entry.alpha and image.get_format() != Image.FORMAT_RGBA8:
			return false
		if image.generate_mipmaps(entry.role == "normal") != OK or not image.has_mipmaps():
			return false
	return true
