extends SceneTree
## Pack the resident HUD, guide panel and button DDS resources into a single lossless UI texture.
## Arguments are the extracted KB/flash/resident directory and output PNG.

var atlas := Image.create_empty(480, 400, false, Image.FORMAT_RGBA8)
var source: String
var failed := false


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 2:
		push_error("Expected the resident directory and output PNG path")
		quit(1)
		return
	source = args[0]
	# Scaleform external bitmap records specify logical dimensions independent
	# of the power-of-two DDS storage dimensions.
	_tile(0x43, 0, 0, 52, 58)
	_tile(0x39, 56, 0, 66, 70)
	_tile(0x1a, 126, 0, 56, 56)
	_tile(0x3c, 186, 0)
	_tile(0x3f, 206, 0)
	_tile(0x30, 244, 0, 196, 8)
	_tile(0x33, 244, 12, 192, 8)
	_tile(0x36, 244, 24, 192, 8)
	_tile(0x21, 244, 36, 139, 8)
	_tile(0x24, 244, 48, 140, 8)
	_tile(0x27, 244, 60, 44, 8)
	_tile(0x2d, 0, 76)
	_tile(0x2c, 128, 76)
	# Clock face, hand and day/night lighting.
	_quad(0x52, 0, 114)
	_tile(0x5b, 88, 114)
	_tile(0x5a, 88, 146)
	_tile(0x54, 110, 114)
	_tile(0x57, 110, 150)
	_tile(0x5e, 180, 114)
	_tile(0x61, 180, 150)
	# Both jewel masks have a 64-pixel vertical travel.
	for i in 2:
		var offset := i * 0x11
		var x := 244 * i
		_quad(0x68 + i * 0x13, x, 224)
		_tile(0x6c + offset, x + 100, 224)
		_tile(0x70 + offset, x + 168, 224)
		_tile(0x6f + offset, x + 168, 288)
	# Tutorial prompt backdrop (resident_guideUI) and the two PS3 glyphs it uses.
	_tile(0x1, 0, 336, 0, 0, "resident_guideUI")
	_tile(0x4, 128, 336, 0, 0, "resident_guideUI")
	_tile(0x17, 256, 336, 0, 0, "resident_Ps3button")
	_tile(0x22, 320, 336, 0, 0, "resident_Ps3button")
	if failed or atlas.save_png(args[1]) != OK:
		quit(1)
		return
	quit()


func _quad(first: int, x: int, y: int) -> void:
	_tile(first, x, y)
	_tile(first - 1, x, y + 64)
	_tile(first - 2, x + 64, y)
	_tile(first - 3, x + 64, y + 64)


func _tile(id: int, x: int, y: int, width := 0, height := 0, movie := "resident_gage") -> void:
	var path := source.path_join("%s_I%X" % [movie, id])
	var tile := Image.new()
	if tile.load_dds_from_buffer(FileAccess.get_file_as_bytes(path)) != OK or tile.decompress() != OK:
		push_error("Failed to decode " + path)
		failed = true
		return
	tile.convert(Image.FORMAT_RGBA8)
	if width > 0:
		tile.resize(width, height, Image.INTERPOLATE_BILINEAR)
	atlas.blit_rect(tile, Rect2i(Vector2i.ZERO, tile.get_size()), Vector2i(x, y))
