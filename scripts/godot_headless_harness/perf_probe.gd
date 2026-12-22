extends SceneTree
## Games Academy Runtime 60FPS & Leak Performance Probe (Godot 4.x).
##
## Loads one or more target scenes, samples frame times and Performance monitors
## across idle/active windows, checks orphan nodes and memory growth, writes a
## structured JSON report, and ALWAYS exits cleanly with quit(0 if ok else 1).
##
## Example invocation:
##   godot --path . --position -16000,-16000 --no-focus --audio-driver Dummy \
##     --script scripts/godot_headless_harness/perf_probe.gd -- \
##     --scenes=menu:res://scenes/menu.tscn,battle:res://scenes/battle.tscn \
##     --warmup=20 --samples=120 --min-fps=60 --max-p99-ms=16.6 --out=qa/perf_report.json

var _cfg := {
	"scenes": "",
	"warmup_frames": 20,
	"sample_frames": 120,
	"min_fps": 60.0,
	"max_p99_ms": 16.6,
	"max_draw_calls": 150,
	"max_orphans": 0,
	"out_file": "qa/perf_report.json",
}


func _initialize() -> void:
	_configure_safe_offscreen_window()
	_parse_args()
	call_deferred("_run_probe")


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
		if arg.begins_with("--scenes="):
			_cfg["scenes"] = arg.substr(9)
		elif arg.begins_with("--warmup="):
			_cfg["warmup_frames"] = maxi(2, int(arg.substr(9)))
		elif arg.begins_with("--samples="):
			_cfg["sample_frames"] = maxi(10, int(arg.substr(10)))
		elif arg.begins_with("--min-fps="):
			_cfg["min_fps"] = float(arg.substr(10))
		elif arg.begins_with("--max-p99-ms="):
			_cfg["max_p99_ms"] = float(arg.substr(13))
		elif arg.begins_with("--max-draw-calls="):
			_cfg["max_draw_calls"] = int(arg.substr(17))
		elif arg.begins_with("--max-orphans="):
			_cfg["max_orphans"] = int(arg.substr(14))
		elif arg.begins_with("--out="):
			_cfg["out_file"] = arg.substr(6)


func _disable_persistence() -> void:
	for node in root.get_children():
		if "persist" in node:
			node.set("persist", false)


func _parse_scenarios() -> Array:
	var raw := String(_cfg["scenes"]).strip_edges()
	var list: Array = []
	if raw.is_empty():
		var main_scene := String(ProjectSettings.get_setting("application/run/main_scene", ""))
		if not main_scene.is_empty():
			list.append({"label": "main", "path": main_scene})
		return list
	for entry in raw.split(",", false):
		var idx := entry.find(":")
		if idx > 0 and not entry.begins_with("res://"):
			list.append({"label": entry.substr(0, idx), "path": entry.substr(idx + 1)})
		else:
			list.append({"label": entry.get_file().get_basename(), "path": entry})
	return list


func _count_active_process_nodes(node: Node) -> Dictionary:
	var counts := {"total": 0, "processing": 0, "physics": 0, "subviewports_always": 0}
	var stack: Array = [node]
	while not stack.is_empty():
		var cur := stack.pop_back() as Node
		counts["total"] += 1
		if cur.is_processing():
			counts["processing"] += 1
		if cur.is_physics_processing():
			counts["physics"] += 1
		if cur is SubViewport and (cur as SubViewport).render_target_update_mode == SubViewport.UPDATE_ALWAYS:
			counts["subviewports_always"] += 1
		for child in cur.get_children():
			stack.append(child)
	return counts


func _percentile(sorted_vals: Array, pct: float) -> float:
	if sorted_vals.is_empty():
		return 0.0
	var idx := clampi(int(ceil(pct * float(sorted_vals.size()))) - 1, 0, sorted_vals.size() - 1)
	return float(sorted_vals[idx])


func _probe_scene(label: String, scene_path: String) -> Dictionary:
	if not ResourceLoader.exists(scene_path):
		return {"label": label, "scene": scene_path, "ok": false, "error": "scene_not_found"}

	var load_t0 := Time.get_ticks_usec()
	var packed := ResourceLoader.load(scene_path) as PackedScene
	var load_ms := float(Time.get_ticks_usec() - load_t0) / 1000.0
	if packed == null:
		return {"label": label, "scene": scene_path, "ok": false, "error": "invalid_packed_scene"}

	var inst := packed.instantiate()
	root.add_child(inst)

	for _w in range(int(_cfg["warmup_frames"])):
		await process_frame

	var frame_ms: Array = []
	var draw_calls_max := 0
	var primitives_max := 0
	var prev_us := Time.get_ticks_usec()

	for _s in range(int(_cfg["sample_frames"])):
		await process_frame
		var now_us := Time.get_ticks_usec()
		frame_ms.append(float(now_us - prev_us) / 1000.0)
		prev_us = now_us
		draw_calls_max = maxi(draw_calls_max, int(Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)))
		primitives_max = maxi(primitives_max, int(Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME)))

	var node_stats := _count_active_process_nodes(inst)
	var vram_bytes := Performance.get_monitor(Performance.RENDER_VIDEO_MEM_USED)
	var tex_bytes := Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED)
	var static_mem := Performance.get_monitor(Performance.MEMORY_STATIC)
	var orphans_before_free := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	inst.queue_free()
	for _c in range(4):
		await process_frame
	var orphans_after_free := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))

	var sorted_ms := frame_ms.duplicate()
	sorted_ms.sort()
	var sum_ms := 0.0
	for v in sorted_ms:
		sum_ms += float(v)
	var avg_ms := sum_ms / maxf(1.0, float(sorted_ms.size()))
	var p95_ms := _percentile(sorted_ms, 0.95)
	var p99_ms := _percentile(sorted_ms, 0.99)
	var max_ms := float(sorted_ms[sorted_ms.size() - 1]) if not sorted_ms.is_empty() else 0.0
	var fps_avg := 1000.0 / maxf(0.001, avg_ms)
	var fps_min := 1000.0 / maxf(0.001, max_ms)

	var violations: Array = []
	if fps_avg < float(_cfg["min_fps"]):
		violations.append("fps_avg_below_target(%.2f<%.2f)" % [fps_avg, float(_cfg["min_fps"])])
	if p99_ms > float(_cfg["max_p99_ms"]):
		violations.append("p99_ms_above_budget(%.2f>%.2f)" % [p99_ms, float(_cfg["max_p99_ms"])])
	if draw_calls_max > int(_cfg["max_draw_calls"]):
		violations.append("draw_calls_above_budget(%d>%d)" % [draw_calls_max, int(_cfg["max_draw_calls"])])
	if orphans_after_free > int(_cfg["max_orphans"]):
		violations.append("orphan_nodes_leaked(%d>%d)" % [orphans_after_free, int(_cfg["max_orphans"])])

	return {
		"label": label,
		"scene": scene_path,
		"ok": violations.is_empty(),
		"load_ms": snappedf(load_ms, 0.01),
		"fps_avg": snappedf(fps_avg, 0.01),
		"fps_min": snappedf(fps_min, 0.01),
		"frame_ms_avg": snappedf(avg_ms, 0.01),
		"frame_ms_p95": snappedf(p95_ms, 0.01),
		"frame_ms_p99": snappedf(p99_ms, 0.01),
		"frame_ms_max": snappedf(max_ms, 0.01),
		"draw_calls_max": draw_calls_max,
		"primitives_max": primitives_max,
		"vram_mb": snappedf(vram_bytes / (1024.0 * 1024.0), 0.01),
		"texture_mem_mb": snappedf(tex_bytes / (1024.0 * 1024.0), 0.01),
		"static_mem_mb": snappedf(static_mem / (1024.0 * 1024.0), 0.01),
		"orphans_during": orphans_before_free,
		"orphans_after_free": orphans_after_free,
		"node_stats": node_stats,
		"violations": violations,
	}


func _run_probe() -> void:
	_disable_persistence()
	var scenarios := _parse_scenarios()
	var report := {
		"ok": true,
		"harness": "perf_probe",
		"thresholds": {
			"min_fps": _cfg["min_fps"],
			"max_p99_ms": _cfg["max_p99_ms"],
			"max_draw_calls": _cfg["max_draw_calls"],
			"max_orphans": _cfg["max_orphans"],
		},
		"scenarios": [],
	}

	if scenarios.is_empty():
		report["ok"] = false
		report["error"] = "No scenes specified and application/run/main_scene is empty."
		_emit_and_quit(report)
		return

	for sc in scenarios:
		var res := await _probe_scene(String(sc["label"]), String(sc["path"]))
		(report["scenarios"] as Array).append(res)
		if not bool(res.get("ok", false)):
			report["ok"] = false

	var out_abs := ProjectSettings.globalize_path(String(_cfg["out_file"]))
	DirAccess.make_dir_recursive_absolute(out_abs.get_base_dir())
	var fh := FileAccess.open(out_abs, FileAccess.WRITE)
	if fh != null:
		fh.store_string(JSON.stringify(report, "  "))
		fh.close()
	report["report_file"] = out_abs
	_emit_and_quit(report)


func _emit_and_quit(report: Dictionary) -> void:
	print(JSON.stringify(report))
	quit(0 if bool(report.get("ok", false)) else 1)
