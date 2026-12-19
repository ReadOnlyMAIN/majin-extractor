extends SceneTree
## Pass the expected CHR IDs after -- to check an imported project or release pack.


func _initialize() -> void:
	_validate.call_deferred()


func _validate() -> void:
	var lab := (load("res://animation_lab/animation_lab.tscn") as PackedScene).instantiate()
	root.add_child(lab)
	await process_frame
	var expected := OS.get_cmdline_user_args()
	if expected.is_empty():
		push_error("Pass the archive names without extensions after --")
		quit(1)
		return
	var failed := false
	for name in expected:
		var path: String = lab.characters_directory.path_join(name).path_join(name + ".glb")
		if lab.paths.count(path) != 1 or not load(path) is PackedScene:
			push_error("Missing or duplicate scene " + path)
			failed = true
	for family in ["chr1", "chr2"]:
		if not lab.paths.has(lab.characters_directory.path_join(family + ".tscn")):
			push_error("Missing customizable scene " + family)
			failed = true
	print("Checked %d archives, %d lab entries" % [expected.size(), lab.paths.size()])
	quit(1 if failed else 0)
