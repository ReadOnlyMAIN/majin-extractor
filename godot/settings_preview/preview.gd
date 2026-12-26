extends Control

const GROUPS := preload("res://options.gd").GROUPS
const ART := "res://main_menu/interface/"
const GOLD := Color("ffe6a1")
const PALE := Color("d3f0f3")
const BLUE := Color("8bddf3")
const VISIBLE_ROWS := 7
var category := 4
var selected := 2
var values := GROUPS.duplicate(true)
var panel := Control.new()
var held := 0
var delay := 0.0


func _ready() -> void:
	panel.size = size
	add_child(panel)
	build()
	if "--capture" in OS.get_cmdline_user_args():
		await get_tree().create_timer(0.6).timeout
		await capture("graphics")
		move(8)
		await capture("scroll")
		choose(5)
		await capture("audio")
		choose(3)
		move(2)
		await capture("display")
		get_tree().quit()


func capture(file: String) -> void:
	await RenderingServer.frame_post_draw
	var image := get_viewport().get_texture().get_image()
	image.save_png("res://" + file + ".png")


func place(item: Control, rect: Rect2) -> void:
	item.mouse_filter = MOUSE_FILTER_IGNORE
	item.position = rect.position
	item.size = rect.size
	panel.add_child(item)


func art(asset: String, rect: Rect2, tint := Color.WHITE) -> TextureRect:
	var image := TextureRect.new()
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.texture = load(ART + asset + ".png")
	image.modulate = tint
	place(image, rect)
	return image


func text_at(caption: String, rect: Rect2, points: int, color: Color, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	var label := Label.new()
	label.text = caption
	label.horizontal_alignment = align
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	label.add_theme_font_size_override("font_size", points)
	label.add_theme_color_override("font_color", color)
	label.add_theme_color_override("font_shadow_color", Color("001528"))
	label.add_theme_constant_override("shadow_outline_size", 3)
	label.add_theme_constant_override("shadow_offset_x", 0)
	label.add_theme_constant_override("shadow_offset_y", 1)
	place(label, rect)


func fade(rect: Rect2, color: Color, vertical := false) -> void:
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array([0, 0.18, 0.82, 1])
	var clear := Color(color, 0)
	gradient.colors = PackedColorArray([clear, color, color, clear])
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill_to = Vector2.DOWN if vertical else Vector2.RIGHT
	var strip := TextureRect.new()
	strip.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	strip.texture = texture
	place(strip, rect)


func target(rect: Rect2, action: Callable) -> void:
	var button := Button.new()
	button.flat = true
	button.focus_mode = FOCUS_NONE
	button.modulate.a = 0
	button.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	place(button, rect)
	button.mouse_filter = MOUSE_FILTER_STOP
	button.pressed.connect(action)


func prompt(x: int, key: String, caption: String, color: Color, action: Callable) -> void:
	var badge := Panel.new()
	var style := StyleBoxFlat.new()
	style.bg_color = Color("061422")
	style.set_border_width_all(2)
	style.border_color = color.darkened(0.2)
	style.set_corner_radius_all(17)
	badge.add_theme_stylebox_override("panel", style)
	place(badge, Rect2(x, 625, 34, 34))
	text_at(key, Rect2(x, 624, 34, 34), 20, color)
	text_at(caption, Rect2(x + 46, 621, 210, 42), 17, PALE, HORIZONTAL_ALIGNMENT_LEFT)
	target(Rect2(x, 620, 190, 44), action)


func frame(asset: String, x: int, y: int, width: int, tint := Color.WHITE) -> void:
	var border := NinePatchRect.new()
	border.texture = load(ART + asset + ".png")
	border.patch_margin_left = 256
	border.patch_margin_right = 256
	border.modulate = tint
	border.scale.x = 0.46
	place(border, Rect2(x, y - 36, width / border.scale.x, 72))


func build() -> void:
	for child in panel.get_children():
		panel.remove_child(child)
		child.queue_free()
	var rows: Array = values[GROUPS.keys()[category]]
	var first := clampi(selected - 3, 0, maxi(0, rows.size() - VISIBLE_ROWS))
	fade(Rect2(0, 0, 1280, 720), Color("00132680"), true)
	art("ornament", Rect2(423, 34, 434, 36))
	text_at("OPTIONS", Rect2(0, 69, 1280, 50), 32, GOLD)
	fade(Rect2(95, 129, 1090, 2), Color("dbc68d99"))
	art("side", Rect2(30, 138, 64, 414)).flip_h = true
	art("side", Rect2(1186, 138, 64, 414))
	fade(Rect2(409, 133, 2, 424), Color("e1cc99aa"), true)
	for i in GROUPS.size():
		var y := 164 + i * 45
		if i == category:
			fade(Rect2(96, y - 19, 292, 38), Color("206589af"))
			frame("row", 86, y, 312)
		text_at(GROUPS.keys()[i], Rect2(92, y - 20, 300, 40), 20, GOLD if i == category else PALE)
		target(Rect2(90, y - 22, 303, 44), choose.bind(i))
	for i in range(first, mini(rows.size(), first + VISIBLE_ROWS)):
		var y := 173 + (i - first) * 57
		var row: Array = rows[i]
		var active := selected == i
		if active:
			fade(Rect2(427, y - 24, 716, 48), Color("005577ec"))
			frame("row", 415, y, 735)
			frame("light", 415, y, 735, Color("88ffff88"))
		elif i < rows.size() - 1 and i + 1 != selected:
			fade(Rect2(466, y + 28, 642, 1), Color("8cc5d555"))
		text_at(row[0], Rect2(516, y - 21, 321, 42), 19, Color.WHITE if active else PALE, HORIZONTAL_ALIGNMENT_LEFT)
		var value: String = row[1][row[2]]
		if row[1] == preload("res://options.gd").LEVELS:
			art("gauge", Rect2(864, y - 16, 136, 32))
			fade(Rect2(880, y - 3, row[2] * 8.3, 6), BLUE)
			text_at(value, Rect2(991, y - 17, 33, 34), 17, GOLD)
		else:
			text_at(value, Rect2(844, y - 21, 200, 42), 19, GOLD if active else BLUE)
		target(Rect2(466, y - 26, 634, 52), select_row.bind(i))
		for direction in [-1, 1]:
			var x: int = 944 + direction * 99
			var icon := art("arrow", Rect2(x - 13, y - 13, 26, 26), Color.WHITE if active else Color("94e5ff66"))
			icon.flip_h = direction == -1
			target(Rect2(x - 19, y - 20, 38, 40), adjust.bind(i, direction))
	if rows.size() > VISIBLE_ROWS:
		var thumb := 324.0 * VISIBLE_ROWS / rows.size()
		var top := 182 + (324 - thumb) * first / (rows.size() - VISIBLE_ROWS)
		fade(Rect2(1157, 169, 3, 350), Color("8bb7c888"), true)
		fade(Rect2(1155, top, 7, thumb), BLUE, true)
		for direction in [-1, 1]:
			var y: int = 344 + direction * 181
			var arrow := art("arrow", Rect2(1146, y - 12, 24, 24))
			arrow.pivot_offset = Vector2(12, 12)
			arrow.rotation = direction * PI / 2
			target(Rect2(1138, y - 18, 40, 36), move.bind(direction))
	art("footer", Rect2(42, 551, 1196, 212))
	text_at(rows[selected][3], Rect2(72, 572, 1136, 42), 18, PALE)
	text_at("LB   /   RB", Rect2(139, 621, 105, 42), 17, GOLD)
	text_at("Catégorie", Rect2(244, 621, 113, 42), 17, PALE)
	target(Rect2(139, 621, 49, 42), choose.bind(category - 1))
	target(Rect2(191, 621, 53, 42), choose.bind(category + 1))
	prompt(411, "A", "Confirmer", Color("80e76e"), adjust.bind(selected, 1))
	prompt(651, "B", "Retour", Color("ff7168"), get_tree().quit)
	prompt(853, "Y", "Valeurs par défaut", Color("ffd34f"), reset_group)


func choose(index: int) -> void:
	category = posmod(index, GROUPS.size())
	selected = 0
	build()


func select_row(index: int) -> void:
	selected = index
	build()


func adjust(index: int, step: int) -> void:
	var row: Array = values[GROUPS.keys()[category]][index]
	row[2] = posmod(row[2] + step, row[1].size())
	select_row(index)


func move(step: int) -> void:
	var next := clampi(selected + step, 0, values[GROUPS.keys()[category]].size() - 1)
	if next != selected:
		select_row(next)


func reset_group() -> void:
	var key: String = GROUPS.keys()[category]
	values[key] = GROUPS[key].duplicate(true)
	build()


func _process(delta: float) -> void:
	var axis := signi(int(Input.get_axis("ui_up", "ui_down") * 2))
	if axis != held:
		held = axis
		delay = 0
	if held:
		delay -= delta
		if delay <= 0:
			move(held)
			delay = 0.16


func _input(event: InputEvent) -> void:
	if not event.is_pressed():
		return
	var key: int = event.keycode if event is InputEventKey else KEY_NONE
	var pad: int = event.button_index if event is InputEventJoypadButton else JOY_BUTTON_INVALID
	if event is InputEventMouseButton:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			move(-1)
		if event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			move(1)
	if key == KEY_ESCAPE or pad == JOY_BUTTON_B:
		get_tree().quit()
	elif key == KEY_Y or pad == JOY_BUTTON_Y:
		reset_group()
	elif key == KEY_PAGEUP or pad == JOY_BUTTON_LEFT_SHOULDER:
		choose(category - 1)
	elif key == KEY_PAGEDOWN or pad == JOY_BUTTON_RIGHT_SHOULDER:
		choose(category + 1)
	elif event.is_action_pressed("ui_left", true):
		adjust(selected, -1)
	elif event.is_action_pressed("ui_right", true) or event.is_action_pressed("ui_accept"):
		adjust(selected, 1)
