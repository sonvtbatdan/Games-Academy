extends SceneTree
## Games Academy Headless Scene Soak & Leak Runner (Godot 4.x).
##
## Repeatedly instantiates, steps, and frees a target scene for N cycles in
## headless mode, tracking Performance.OBJECT_ORPHAN_NODE_COUNT and static
## memory growth to catch reference cycles and leaked nodes early.
##
## Example invocation:
##   godot --headless --path . --script scripts/godot_headless_harness/soak_runner.gd -- \
##     --cycles=100 --scene=res://scenes/main.tscn --out=qa/soak_report.json

var _cfg := {
	"scene": "",
	"cycles": 100,
	"step_frames": 3,
	"max_orphan_growth": 0,
	"max_mem_growth_mb": 64.0,
	"out_file": "qa/soak_report.json",
}


func _initialize() -> void:
	_parse_args()
	call_deferred("_run_soak")


func _parse_args() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--scene="):
			_cfg["scene"] = arg.substr(8).strip_edges()
		elif arg.begins_with("--cycles="):
			_cfg["cycles"] = maxi(1, int(arg.substr(9)))
		elif arg.begins_with("--step-frames="):
			_cfg["step_frames"] = maxi(1, int(arg.substr(14)))
		elif arg.begins_with("--max-orphan-growth="):
			_cfg["max_orphan_growth"] = maxi(0, int(arg.substr(20)))
		elif arg.begins_with("--max-mem-growth-mb="):
			_cfg["max_mem_growth_mb"] = maxf(0.1, float(arg.substr(20)))
		elif arg.begins_with("--out="):
			_cfg["out_file"] = arg.substr(6).strip_edges()


func _disable_persistence() -> void:
	for node in root.get_children():
		if "persist" in node:
			node.set("persist", false)
		if node.has_method("set_persist"):
			node.call("set_persist", false)


func _resolve_scene_path() -> String:
	var s := String(_cfg["scene"]).strip_edges()
	if not s.is_empty():
		return s
	return String(ProjectSettings.get_setting("application/run/main_scene", ""))


func _run_soak() -> void:
	var started_ms := Time.get_ticks_msec()
	_disable_persistence()
	var scene_path := _resolve_scene_path()
	var cycles := int(_cfg["cycles"])
	var step_frames := int(_cfg["step_frames"])

	var report := {
		"ok": true,
		"harness": "soak_runner",
		"scene": scene_path,
		"cycles_requested": cycles,
		"cycles_completed": 0,
		"step_frames": step_frames,
		"orphans_start": 0,
		"orphans_end": 0,
		"orphans_peak": 0,
		"orphan_growth": 0,
		"static_mem_start_mb": 0.0,
		"static_mem_end_mb": 0.0,
		"static_mem_peak_mb": 0.0,
		"static_mem_growth_mb": 0.0,
		"thresholds": {
			"max_orphan_growth": int(_cfg["max_orphan_growth"]),
			"max_mem_growth_mb": float(_cfg["max_mem_growth_mb"]),
		},
		"violations": [],
		"elapsed_ms": 0,
	}

	if scene_path.is_empty() or not ResourceLoader.exists(scene_path):
		report["ok"] = false
		(report["violations"] as Array).append("scene_not_found:%s" % scene_path)
		_write_and_quit(report, started_ms)
		return

	var packed := ResourceLoader.load(scene_path) as PackedScene
	if packed == null:
		report["ok"] = false
		(report["violations"] as Array).append("invalid_packed_scene:%s" % scene_path)
		_write_and_quit(report, started_ms)
		return

	# Warm up one cycle so static caches/autoload pools stabilize before baseline
	var warm := packed.instantiate()
	if warm != null:
		root.add_child(warm)
		for _wf in range(2):
			await process_frame
		warm.queue_free()
		for _wc in range(3):
			await process_frame

	var orphans_start := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var mem_start := float(Performance.get_monitor(Performance.MEMORY_STATIC))
	var orphans_peak := orphans_start
	var mem_peak := mem_start

	var completed := 0
	for _c in range(cycles):
		var inst := packed.instantiate()
		if inst == null:
			report["ok"] = false
			(report["violations"] as Array).append("instantiate_returned_null_at_cycle_%d" % completed)
			break
		root.add_child(inst)
		for _f in range(step_frames):
			await process_frame
		inst.queue_free()
		await process_frame
		await process_frame
		completed += 1

		var cur_orphans := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
		var cur_mem := float(Performance.get_monitor(Performance.MEMORY_STATIC))
		orphans_peak = maxi(orphans_peak, cur_orphans)
		mem_peak = maxf(mem_peak, cur_mem)

	for _post in range(4):
		await process_frame

	var orphans_end := int(Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT))
	var mem_end := float(Performance.get_monitor(Performance.MEMORY_STATIC))
	var orphan_growth := orphans_end - orphans_start
	var mem_growth_mb := (mem_end - mem_start) / (1024.0 * 1024.0)

	report["cycles_completed"] = completed
	report["orphans_start"] = orphans_start
	report["orphans_end"] = orphans_end
	report["orphans_peak"] = orphans_peak
	report["orphan_growth"] = orphan_growth
	report["static_mem_start_mb"] = snappedf(mem_start / (1024.0 * 1024.0), 0.01)
	report["static_mem_end_mb"] = snappedf(mem_end / (1024.0 * 1024.0), 0.01)
	report["static_mem_peak_mb"] = snappedf(mem_peak / (1024.0 * 1024.0), 0.01)
	report["static_mem_growth_mb"] = snappedf(mem_growth_mb, 0.01)

	if orphan_growth > int(_cfg["max_orphan_growth"]):
		(report["violations"] as Array).append("orphan_node_growth(%d>%d)" % [orphan_growth, int(_cfg["max_orphan_growth"])])
	if mem_growth_mb > float(_cfg["max_mem_growth_mb"]):
		(report["violations"] as Array).append("static_mem_growth_mb(%.2f>%.2f)" % [mem_growth_mb, float(_cfg["max_mem_growth_mb"])])

	if not (report["violations"] as Array).is_empty():
		report["ok"] = false

	_write_and_quit(report, started_ms)


func _write_and_quit(report: Dictionary, started_ms: int) -> void:
	report["elapsed_ms"] = Time.get_ticks_msec() - started_ms
	var out_abs := ProjectSettings.globalize_path(String(_cfg["out_file"]))
	DirAccess.make_dir_recursive_absolute(out_abs.get_base_dir())
	var fh := FileAccess.open(out_abs, FileAccess.WRITE)
	if fh != null:
		fh.store_string(JSON.stringify(report, "  "))
		fh.close()
	report["report_file"] = out_abs
	print(JSON.stringify(report))
	quit(0 if bool(report.get("ok", false)) else 1)
