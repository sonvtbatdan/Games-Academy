extends SceneTree
## Games Academy Offscreen Visual & Real-Coordinate Pointer/Swipe QA Harness (Godot 4.x).
##
## Runs a project offscreen without stealing focus or writing user save files,
## captures desktop (16:9) & mobile (9:16) screenshots, audits Control hitboxes
## AND pointer-eating MOUSE_FILTER_STOP layout containers, injects real
## Viewport.push_input() clicks/taps/swipes, asserts visual state transition,
## and emits a structured JSON report.
##
## Example invocation:
##   godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
##     --script scripts/godot_headless_harness/offscreen_shots.gd -- \
##     --scene=res://scenes/main.tscn --out=qa/shots \
##     --viewports=mobile_9x16:540x960 \
##     --taps=PlayButton --clicks=0.75,0.50 --swipes=0.50,0.50>0.25,0.50 \
##     --settle-frames=8

var _cfg := {
	"scene": "",
	"out_dir": "qa/shots",
	"viewports": "desktop_16x9:1280x720,mobile_9x16:390x844",
	"taps": "",
	"clicks": "",
	"swipes": "",
	"settle_frames": 8,
	"min_hitbox_px": 24.0,
	"strict_mouse_filter": true,
	"require_visual_change": true,
}

const CONTAINER_CLASSES := [
	"MarginContainer",
	"BoxContainer",
	"VBoxContainer",
	"HBoxContainer",
	"GridContainer",
	"CenterContainer",
	"FlowContainer",
	"AspectRatioContainer",
]


func _initialize() -> void:
	_configure_safe_offscreen_window()
	_parse_args()
	call_deferred("_run_suite")


func _configure_safe_offscreen_window() -> void:
	if DisplayServer.get_name().to_lower() == "headless":
		return
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_ALWAYS_ON_TOP, false)
	DisplayServer.window_set_flag(DisplayServer.WINDOW_FLAG_NO_FOCUS, true)
	var screen_count := DisplayServer.get_screen_count()
	var primary := DisplayServer.get_primary_screen()
	if screen_count >= 2:
		for s in range(screen_count):
			if s != primary:
				var pos := DisplayServer.screen_get_position(s)
				DisplayServer.window_set_position(pos + Vector2i(32, 32))
				return
	DisplayServer.window_set_position(Vector2i(-16000, -16000))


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
		elif arg.begins_with("--clicks="):
			_cfg["clicks"] = arg.substr(9)
		elif arg.begins_with("--swipes="):
			_cfg["swipes"] = arg.substr(9)
		elif arg.begins_with("--settle-frames="):
			_cfg["settle_frames"] = maxi(2, int(arg.substr(16)))
		elif arg.begins_with("--min-hitbox="):
			_cfg["min_hitbox_px"] = maxf(4.0, float(arg.substr(13)))
		elif arg.begins_with("--strict-mouse-filter="):
			_cfg["strict_mouse_filter"] = arg.substr(22) != "0"
		elif arg.begins_with("--require-visual-change="):
			_cfg["require_visual_change"] = arg.substr(24) != "0"


func _disable_persistence() -> void:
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
	var pointer_eating_containers: Array = []
	var text_overflow_controls: Array = []
	var overlapping_buttons: Array = []
	var visible_buttons: Array = []
	var vp_rect := root.get_visible_rect()
	if vp_rect.size.x <= 1.0 or vp_rect.size.y <= 1.0:
		vp_rect = Rect2(Vector2.ZERO, Vector2(vp_size))
	var min_hit := float(_cfg["min_hitbox_px"])

	for c in controls:
		var ctrl := c as Control
		var r := ctrl.get_global_rect()
		if r.size.x <= 0.5 or r.size.y <= 0.5:
			zero_size_controls.append(str(ctrl.get_path()))
			continue
		if ctrl is BaseButton:
			visible_buttons.append({"node": ctrl, "rect": r})
			if r.size.x < min_hit or r.size.y < min_hit:
				tiny_buttons.append({"path": str(ctrl.get_path()), "size": [r.size.x, r.size.y]})
		if ctrl is Label or ctrl is Button or ctrl is RichTextLabel:
			var raw_min := ctrl.get_minimum_size()
			var comb_min := ctrl.get_combined_minimum_size()
			var req_x := maxf(raw_min.x, comb_min.x)
			var req_y := maxf(raw_min.y, comb_min.y)
			if req_x > ctrl.size.x + 2.0 or req_y > ctrl.size.y + 2.0:
				text_overflow_controls.append({
					"path": str(ctrl.get_path()),
					"class": ctrl.get_class(),
					"size": [ctrl.size.x, ctrl.size.y],
					"min_size": [req_x, req_y],
				})
		if not vp_rect.intersects(r):
			out_of_bounds_controls.append({"path": str(ctrl.get_path()), "rect": [r.position.x, r.position.y, r.size.x, r.size.y]})
		if ctrl.get_class() in CONTAINER_CLASSES and ctrl.mouse_filter == Control.MOUSE_FILTER_STOP:
			pointer_eating_containers.append({
				"path": str(ctrl.get_path()),
				"class": ctrl.get_class(),
				"size": [r.size.x, r.size.y],
			})

	for i in range(visible_buttons.size()):
		var a_node := visible_buttons[i]["node"] as BaseButton
		var a_rect := visible_buttons[i]["rect"] as Rect2
		var a_parent := a_node.get_parent()
		for j in range(i + 1, visible_buttons.size()):
			var b_node := visible_buttons[j]["node"] as BaseButton
			if b_node.get_parent() != a_parent:
				continue
			var b_rect := visible_buttons[j]["rect"] as Rect2
			if a_rect.intersects(b_rect):
				var inter := a_rect.intersection(b_rect)
				var area := inter.size.x * inter.size.y
				if area > 4.0:
					overlapping_buttons.append({
						"a": str(a_node.get_path()),
						"b": str(b_node.get_path()),
						"overlap_area_px2": snappedf(area, 0.01),
						"overlap_rect": [inter.position.x, inter.position.y, inter.size.x, inter.size.y],
					})

	return {
		"visible_controls": controls.size(),
		"zero_size_controls": zero_size_controls,
		"tiny_buttons": tiny_buttons,
		"out_of_bounds_controls": out_of_bounds_controls,
		"pointer_eating_containers": pointer_eating_containers,
		"text_overflow_controls": text_overflow_controls,
		"overlapping_buttons": overlapping_buttons,
	}


func _find_control_by_name(node: Node, target_name: String) -> Control:
	if node is Control and node.name == target_name:
		return node as Control
	for child in node.get_children():
		var hit := _find_control_by_name(child, target_name)
		if hit != null:
			return hit
	return null


func _frame_signature() -> String:
	var tex := root.get_texture()
	if tex == null:
		return ""
	var img := tex.get_image()
	if img == null or img.is_empty():
		return ""
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	ctx.update(img.get_data())
	return ctx.finish().hex_encode()


func _resolve_point(spec: String, vp_size: Vector2i) -> Vector2:
	var xy := spec.strip_edges().split(",", false)
	if xy.size() != 2:
		return Vector2(-1.0, -1.0)
	var x_val := float(xy[0])
	var y_val := float(xy[1])
	var logical_sz := root.get_visible_rect().size
	if logical_sz.x <= 1.0 or logical_sz.y <= 1.0:
		logical_sz = Vector2(vp_size)
	if x_val >= 0.0 and x_val <= 1.0 and y_val >= 0.0 and y_val <= 1.0:
		return Vector2(x_val * logical_sz.x, y_val * logical_sz.y)
	return Vector2(x_val, y_val)


func _simulate_tap_at(pos: Vector2) -> void:
	var down := InputEventMouseButton.new()
	down.button_index = MOUSE_BUTTON_LEFT
	down.pressed = true
	down.position = pos
	down.global_position = pos
	root.push_input(down)
	await process_frame

	var up := InputEventMouseButton.new()
	up.button_index = MOUSE_BUTTON_LEFT
	up.pressed = false
	up.position = pos
	up.global_position = pos
	root.push_input(up)
	await _settle(int(_cfg["settle_frames"]))


func _simulate_swipe(from_pos: Vector2, to_pos: Vector2) -> void:
	var down := InputEventMouseButton.new()
	down.button_index = MOUSE_BUTTON_LEFT
	down.pressed = true
	down.position = from_pos
	down.global_position = from_pos
	root.push_input(down)
	await process_frame

	var steps := 5
	var prev := from_pos
	for i in range(1, steps + 1):
		var p := from_pos.lerp(to_pos, float(i) / float(steps))
		var mot := InputEventMouseMotion.new()
		mot.button_mask = MOUSE_BUTTON_MASK_LEFT
		mot.position = p
		mot.global_position = p
		mot.relative = p - prev
		root.push_input(mot)
		prev = p
		await process_frame

	var up := InputEventMouseButton.new()
	up.button_index = MOUSE_BUTTON_LEFT
	up.pressed = false
	up.position = to_pos
	up.global_position = to_pos
	root.push_input(up)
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
	var click_specs := String(_cfg["clicks"]).split(";", false)
	var swipe_specs := String(_cfg["swipes"]).split(";", false)
	var req_change := bool(_cfg["require_visual_change"])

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
		if not bool(base_shot.get("captured", false)):
			report["ok"] = false
			(report["errors"] as Array).append("Initial screenshot capture failed for %s: %s" % [label, String(base_shot.get("reason", "unknown"))])
		var tap_results: Array = []
		var gesture_results: Array = []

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
			var before_sig := _frame_signature()
			var center := rect.get_center()
			await _simulate_tap_at(center)
			var after_sig := _frame_signature()
			var sig_valid := not before_sig.is_empty() and not after_sig.is_empty()
			var changed := sig_valid and (before_sig != after_sig)
			var tap_shot := _capture_viewport(out_abs.path_join("%s_tap%d_%s.png" % [label, idx + 1, target_name]))
			var shot_ok := bool(tap_shot.get("captured", false))
			var tap_ok := sig_valid and shot_ok and (changed or not req_change)
			var tap_reason := ""
			if not sig_valid:
				tap_reason = "empty_frame_signature"
			elif not shot_ok:
				tap_reason = "screenshot_capture_failed"
			elif not tap_ok:
				tap_reason = "input_had_no_visual_effect"
			if not tap_ok:
				report["ok"] = false
			tap_results.append({
				"target": target_name,
				"ok": tap_ok,
				"changed": changed,
				"reason": tap_reason,
				"center": [center.x, center.y],
				"hitbox": [rect.size.x, rect.size.y],
				"shot": tap_shot,
			})

		for c_idx in range(click_specs.size()):
			var c_spec := String(click_specs[c_idx]).strip_edges()
			if c_spec.is_empty():
				continue
			var pt := _resolve_point(c_spec, vp_size)
			var before_c := _frame_signature()
			await _simulate_tap_at(pt)
			var after_c := _frame_signature()
			var sig_valid_c := not before_c.is_empty() and not after_c.is_empty()
			var changed_c := sig_valid_c and (before_c != after_c)
			var shot_c := _capture_viewport(out_abs.path_join("%s_click%d.png" % [label, c_idx + 1]))
			var shot_ok_c := bool(shot_c.get("captured", false))
			var ok_c := sig_valid_c and shot_ok_c and (changed_c or not req_change)
			var reason_c := ""
			if not sig_valid_c:
				reason_c = "empty_frame_signature"
			elif not shot_ok_c:
				reason_c = "screenshot_capture_failed"
			elif not ok_c:
				reason_c = "input_had_no_visual_effect"
			if not ok_c:
				report["ok"] = false
			gesture_results.append({
				"kind": "click",
				"spec": c_spec,
				"pos": [pt.x, pt.y],
				"ok": ok_c,
				"changed": changed_c,
				"reason": reason_c,
				"shot": shot_c,
			})

		for s_idx in range(swipe_specs.size()):
			var s_spec := String(swipe_specs[s_idx]).strip_edges()
			if s_spec.is_empty() or not s_spec.contains(">"):
				continue
			var pair := s_spec.split(">", false)
			var p_from := _resolve_point(pair[0], vp_size)
			var p_to := _resolve_point(pair[1], vp_size)
			var before_s := _frame_signature()
			await _simulate_swipe(p_from, p_to)
			var after_s := _frame_signature()
			var sig_valid_s := not before_s.is_empty() and not after_s.is_empty()
			var changed_s := sig_valid_s and (before_s != after_s)
			var shot_s := _capture_viewport(out_abs.path_join("%s_swipe%d.png" % [label, s_idx + 1]))
			var shot_ok_s := bool(shot_s.get("captured", false))
			var ok_s := sig_valid_s and shot_ok_s and (changed_s or not req_change)
			var reason_s := ""
			if not sig_valid_s:
				reason_s = "empty_frame_signature"
			elif not shot_ok_s:
				reason_s = "screenshot_capture_failed"
			elif not ok_s:
				reason_s = "input_had_no_visual_effect"
			if not ok_s:
				report["ok"] = false
			gesture_results.append({
				"kind": "swipe",
				"spec": s_spec,
				"from": [p_from.x, p_from.y],
				"to": [p_to.x, p_to.y],
				"ok": ok_s,
				"changed": changed_s,
				"reason": reason_s,
				"shot": shot_s,
			})

		var post_layout := _audit_layout(inst, vp_size)
		if (layout["zero_size_controls"] as Array).size() > 0 or (layout["out_of_bounds_controls"] as Array).size() > 0:
			report["ok"] = false
		if (layout["text_overflow_controls"] as Array).size() > 0 or (post_layout["text_overflow_controls"] as Array).size() > 0:
			report["ok"] = false
		if (layout["overlapping_buttons"] as Array).size() > 0 or (post_layout["overlapping_buttons"] as Array).size() > 0:
			report["ok"] = false
		if bool(_cfg["strict_mouse_filter"]) and ((layout["pointer_eating_containers"] as Array).size() > 0 or (post_layout["pointer_eating_containers"] as Array).size() > 0):
			report["ok"] = false

		(report["viewports"] as Array).append({
			"label": label,
			"size": [vp_size.x, vp_size.y],
			"initial_shot": base_shot,
			"layout_audit": layout,
			"post_layout_audit": post_layout,
			"taps": tap_results,
			"gestures": gesture_results,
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
	quit(0 if bool(report.get("ok", false)) else 1)
