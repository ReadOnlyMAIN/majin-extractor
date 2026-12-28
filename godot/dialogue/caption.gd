extends CanvasLayer
## Subtitle box shared by the demos and the talking animals.

var caption := Label.new()


## Call once, after adding this layer to the tree.
func setup(prefs: Dictionary, canvas_layer: int) -> void:
	layer = canvas_layer
	caption.mouse_filter = Control.MOUSE_FILTER_IGNORE
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	add_child(caption)
	caption.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	caption.offset_left = 0
	caption.offset_right = 0
	caption.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caption.grow_vertical = Control.GROW_DIRECTION_BEGIN
	caption.offset_bottom = -68
	caption.offset_top = -68
	caption.hide()
	apply_style(prefs)
	get_viewport().size_changed.connect(_layout_caption)


func apply_style(prefs: Dictionary) -> void:
	var style := StyleBoxFlat.new()
	style.bg_color = Color(0, 0, 0, [0.0, 0.65, 1.0][prefs.background])
	style.set_content_margin_all(8)
	style.content_margin_left = 16
	style.content_margin_right = 16
	style.set_corner_radius_all(6)
	caption.add_theme_stylebox_override("normal", style)
	caption.add_theme_font_size_override("font_size", [19, 24, 30][prefs.subtitle_size])
	caption.add_theme_color_override("font_color", Color.WHITE)
	caption.add_theme_color_override("font_outline_color", Color.BLACK)
	caption.add_theme_constant_override("outline_size", [3, 4, 5][prefs.subtitle_size])
	_layout_caption()


## Show the translation of a key, or nothing for an empty key.
func show_line(key: String) -> void:
	if caption.text == key and caption.visible == not key.is_empty():
		return
	caption.text = key
	caption.visible = not key.is_empty()
	_layout_caption()


func _layout_caption() -> void:
	if caption.text.is_empty():
		return
	# Measure the translated line before wrapping it to the available width.
	caption.autowrap_mode = TextServer.AUTOWRAP_OFF
	var available := minf(caption.get_viewport_rect().size.x * 0.8, 920.0)
	var width := minf(caption.get_minimum_size().x, available)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	caption.offset_left = -floorf(width * 0.5)
	caption.offset_right = ceilf(width * 0.5)
	var height := caption.get_minimum_size().y
	caption.update_minimum_size()
	caption.size.y = height


func _notification(what: int) -> void:
	if what == NOTIFICATION_TRANSLATION_CHANGED and is_node_ready():
		_layout_caption.call_deferred()
