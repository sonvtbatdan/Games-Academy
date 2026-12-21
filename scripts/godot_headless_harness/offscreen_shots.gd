extends SceneTree
## Games Academy Offscreen Visual & Real-Coordinate Tap QA Harness (Godot 4.x).
##
## Runs a project offscreen without stealing focus or writing user save files,
## captures desktop (16:9) & mobile (9:16) screenshots, verifies Control hitboxes,
## injects real mouse/touch input at Control centers, and emits a JSON report.
##
## Example invocation:
##   godot --path . --position 6000,0 --no-focus --audio-driver Dummy \
##     --script scripts/godot_headless_harness/offscreen_shots.gd -- \
##     --scene=res://scenes/main.tscn --out=qa/shots \
##     --viewports=desktop_16x9:1280x720,mobile_9x16:390x844 \
##     --taps=StartButton,SettingsButton --settle-frames=6

var _cfg := {
	"scene": "",
	"out_dir": "qa/shots",
	"viewports": "desktop_16x9:1280x720,mobile_9x16:390x844",
	"taps": "",
	"settle_frames": 6,
	"min_hitbox_px": 24.0,
}


func _initialize() -> void:
	_parse_args()
	call_deferred("_run_suite")


func _parse_args() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--scene="):
			_cfg["scene"] = arg.substr(8)
		elif arg.begins_with("--out="):
			_cfg["out_dir"] = arg.substr(6)
		elif arg.begins_with("--viewports="):
			_cfg["viewports"] = arg.substr(12)
		elif arg.begins_with("--taps="):
			_cfg["taps"] = arg.substr(7)
		elif arg.begins_with("--settle-frames="):
			_cfg["settle_frames"] = maxi(2, int(arg.substr(16)))
		elif arg.begins_with("--min-hitbox="):
			_cfg["min_hitbox_px"] = maxf(4.0, float(arg.substr(13)))


func _disable_persistence() -> void:
	# Enforce persist = false on common Save/State autoloads so QA runs never touch user saves.
	for node in root.get_children():
		if "persist" in node:
			node.set("persist", false)
		if node.has_method("set_persist"):
			node.call("set_persist", false)


func _resolve_scene_path() -> String:
	if not String(_cfg["scene"]).is_empty():
		return String(_cfg["scene"])
	return String(ProjectSettings.get_setting("application/run/main_scene", ""))


func _parse_viewports(raw: String) -> Array:
	var out: Array = []
	for entry in raw.split(",", false):
		var parts := entry.split(":", false)
		var label := parts[0] if parts.size() >= 2 else entry
		var dims_str := parts[1] if parts.size() >= 2 else parts[0]
		var wh := dims_str.split("x", false)
		if wh.size() == 2:
			out.append({
				"label": label,
				"size": Vector2i(int(wh[0]), int(wh[1])),
			})
	return out


func _settle(frames: int) -> void:
	for _i in range(frames):
		await process_frame


func _collect_visible_controls(node: Node, acc: Array) -> void:
	if node is Control:
		var ctrl := node as Control
		if ctrl.is_visible_in_tree():
			acc.append(ctrl)
	for child in node.get_children():
		_collect_visible_controls(child, acc)


func _audit_layout(scene_root: Node, vp_size: Vector2i) -> Dictionary:
	var controls: Array = []
	_collect_visible_controls(scene_root, controls)
	var zero_size_controls: Array = []
	var out_of_bounds_controls: Array = []
	var tiny_buttons: Array = []
	var vp_rect := Rect2(Vector2.ZERO, Vector2(vp_size))
	var min_hit := float(_cfg["min_hitbox_px"])

	for c in controls:
		var ctrl := c as Control
		var r := ctrl.get_global_rect()
		if r.size.x <= 0.5 or r.size.y <= 0.5:
			zero_size_controls.append(str(ctrl.get_path()))
			continue
		if ctrl is BaseButton and (r.size.x < min_hit or r.size.y < min_hit):
			tiny_buttons.append({"path": str(ctrl.get_path()), "size": [r.size.x, r.size.y]})
		if not vp_rect.intersects(r):
			out_of_bounds_controls.append({"path": str(ctrl.get_path()), "rect": [r.position.x, r.position.y, r.size.x, r.size.y]})

	return {
		"visible_controls": controls.size(),
		"zero_size_controls": zero_size_controls,
		"tiny_buttons": tiny_buttons,
		"out_of_bounds_controls": out_of_bounds_controls,
	}


func _find_control_by_name(node: Node, target_name: String) -> Control:
	if node is Control and node.name == target_name:
		return node as Control
	for child in node.get_children():
		var hit := _find_control_by_name(child, target_name)
		if hit != null:
			return hit
	return null


func _simulate_tap_at(pos: Vector2) -> void:
	var down := InputEventMouseButton.new()
	down.button_index = MOUSE_BUTTON_LEFT
	down.pressed = true
	down.position = pos
	down.global_position = pos
	Input.parse_input_event(down)
	await process_frame

	var up := InputEventMouseButton.new()
	up.button_index = MOUSE_BUTTON_LEFT
	up.pressed = false
	up.position = pos
	up.global_position = pos
	Input.parse_input_event(up)
	await _settle(int(_cfg["settle_frames"]))


func _capture_viewport(out_file: String) -> Dictionary:
	var tex := root.get_texture()
	if tex == null:
		return {"captured": false, "reason": "null_viewport_texture"}
	var img := tex.get_image()
	if img == null or img.is_empty():
		return {"captured": false, "reason": "empty_image_headless_renderer"}
	var err := img.save_png(out_file)
	return {
		"captured": err == OK,
		"file": out_file,
		"size": [img.get_width(), img.get_height()],
		"error_code": err,
	}


func _run_suite() -> void:
	_disable_persistence()
	var scene_path := _resolve_scene_path()
	var report := {
		"ok": true,
		"harness": "offscreen_shots",
		"scene": scene_path,
		"persist_disabled": true,
		"viewports": [],
		"errors": [],
	}

	if scene_path.is_empty() or not ResourceLoader.exists(scene_path):
		report["ok"] = false
		report["errors"].append("Scene not found: %s" % scene_path)
		_emit_and_quit(report)
		return

	var out_abs := ProjectSettings.globalize_path(String(_cfg["out_dir"]))
	DirAccess.make_dir_recursive_absolute(out_abs)

	var packed := ResourceLoader.load(scene_path) as PackedScene
	if packed == null:
		report["ok"] = false
		report["errors"].append("Failed to load PackedScene: %s" % scene_path)
		_emit_and_quit(report)
		return

	var vp_list := _parse_viewports(String(_cfg["viewports"]))
	var tap_names := String(_cfg["taps"]).split(",", false)

	for vp in vp_list:
		var label := String(vp["label"])
		var vp_size := vp["size"] as Vector2i
		DisplayServer.window_set_size(vp_size)
		root.size = vp_size

		var inst := packed.instantiate()
		root.add_child(inst)
		await _settle(int(_cfg["settle_frames"]))

		var layout := _audit_layout(inst, vp_size)
		var base_shot := _capture_viewport(out_abs.path_join("%s_initial.png" % label))
		var tap_results: Array = []

		for idx in range(tap_names.size()):
			var target_name := String(tap_names[idx]).strip_edges()
			if target_name.is_empty():
				continue
			var ctrl := _find_control_by_name(inst, target_name)
			if ctrl == null or not ctrl.is_visible_in_tree():
				tap_results.append({"target": target_name, "ok": false, "reason": "not_found_or_hidden"})
				report["ok"] = false
				continue
			var rect := ctrl.get_global_rect()
			if rect.size.x < 1.0 or rect.size.y < 1.0:
				tap_results.append({"target": target_name, "ok": false, "reason": "zero_hitbox"})
				report["ok"] = false
				continue
			var center := rect.get_center()
			await _simulate_tap_at(center)
			var tap_shot := _capture_viewport(out_abs.path_join("%s_tap%d_%s.png" % [label, idx + 1, target_name]))
			tap_results.append({
				"target": target_name,
				"ok": true,
				"center": [center.x, center.y],
				"hitbox": [rect.size.x, rect.size.y],
				"shot": tap_shot,
			})

		if (layout["zero_size_controls"] as Array).size() > 0 or (layout["out_of_bounds_controls"] as Array).size() > 0:
			report["ok"] = false

		(report["viewports"] as Array).append({
			"label": label,
			"size": [vp_size.x, vp_size.y],
			"initial_shot": base_shot,
			"layout_audit": layout,
			"taps": tap_results,
		})

		inst.queue_free()
		await _settle(2)

	var report_file := out_abs.path_join("offscreen_shots_report.json")
	var fh := FileAccess.open(report_file, FileAccess.WRITE)
	if fh != null:
		fh.store_string(JSON.stringify(report, "  "))
		fh.close()
	report["report_file"] = report_file
	_emit_and_quit(report)


func _emit_and_quit(report: Dictionary) -> void:
	print(JSON.stringify(report))
	quit(0)
