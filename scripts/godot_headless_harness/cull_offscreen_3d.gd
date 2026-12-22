extends SceneTree
## Games Academy 3D Offscreen Frustum Culling Analyzer (Godot 4.x).
##
## Sweeps all Camera3D rigs (including expanded wide-frustum safety envelopes for
## aspect ratios and dynamic zoom), protects critical structural pieces, identifies
## MeshInstance3D nodes that NEVER enter any camera frustum, generates editor index
## remap tables (`piece#old -> piece#new`), and flags 0-reference .glb/.gltf assets.
##
## Strictly READ-ONLY: emits a JSON plan consumed by your scene/JSON pruner.
##
## Example invocation:
##   godot --headless --path . --script scripts/godot_headless_harness/cull_offscreen_3d.gd -- \
##     --scene=res://scenes/arena_3d.tscn --out=qa/cull_plan.json \
##     --protected=gate,water,lava,floor,skirt,sky

const WIDE_FRUSTUM_SCALE := 1.25
const WIDE_FRAME_ZOOM := 1.15
const AABB_EXPAND := 0.15

const DEFAULT_PROTECTED_PIECES: Array[String] = [
	"gate",
	"portal",
	"water",
	"lava",
	"floor",
	"ground",
	"skirt",
	"backdrop",
	"sky",
	"horizon",
]

var _cfg := {
	"scene": "",
	"out_file": "qa/cull_plan.json",
	"protected": "",
	"aspects": "1.7778,0.4615,1.3333",
}


func _initialize() -> void:
	_configure_safe_offscreen_window()
	_parse_args()
	call_deferred("_run_cull_analysis")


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
			_cfg["out_file"] = arg.substr(6)
		elif arg.begins_with("--protected="):
			_cfg["protected"] = arg.substr(12)
		elif arg.begins_with("--aspects="):
			_cfg["aspects"] = arg.substr(10)


func _build_protected_tokens() -> Array[String]:
	var tokens: Array[String] = DEFAULT_PROTECTED_PIECES.duplicate()
	for extra in String(_cfg["protected"]).split(",", false):
		var t := extra.strip_edges().to_lower()
		if not t.is_empty() and not tokens.has(t):
			tokens.append(t)
	return tokens


func _is_protected(node_name: String, node_path: String, tokens: Array[String]) -> String:
	var low_name := node_name.to_lower()
	var low_path := node_path.to_lower()
	for tok in tokens:
		if low_name.contains(tok) or low_path.contains(tok):
			return tok
	return ""


func _collect_typed(root_node: Node, cameras: Array, meshes: Array) -> void:
	if root_node is Camera3D:
		cameras.append(root_node)
	elif root_node is MeshInstance3D:
		meshes.append(root_node)
	for child in root_node.get_children():
		_collect_typed(child, cameras, meshes)


func _world_aabb(mi: MeshInstance3D) -> AABB:
	var local_aabb := mi.get_aabb()
	if local_aabb.size.length_squared() <= 0.000001:
		return AABB(mi.global_position - Vector3.ONE * AABB_EXPAND, Vector3.ONE * (AABB_EXPAND * 2.0))
	var xf := mi.global_transform
	var first := xf * local_aabb.get_endpoint(0)
	var world_box := AABB(first, Vector3.ZERO)
	for i in range(1, 8):
		world_box = world_box.expand(xf * local_aabb.get_endpoint(i))
	return world_box.grow(AABB_EXPAND)


func _aabb_visible_in_camera(box: AABB, cam: Camera3D, aspect: float) -> bool:
	var cam_inv := cam.global_transform.affine_inverse()
	var near_z := cam.near
	var far_z := cam.far
	var proj_ortho := cam.projection == Camera3D.PROJECTION_ORTHOGONAL

	var min_x := INF
	var max_x := -INF
	var min_y := INF
	var max_y := -INF
	var any_in_depth := false

	for i in range(8):
		var corner_cam := cam_inv * box.get_endpoint(i)
		var depth := -corner_cam.z
		if depth >= near_z and depth <= far_z:
			any_in_depth = true
		var safe_depth := maxf(near_z, depth)
		var half_h := 1.0
		if proj_ortho:
			half_h = (cam.size * 0.5) * WIDE_FRAME_ZOOM * WIDE_FRUSTUM_SCALE
		else:
			var fov_rad := deg_to_rad(clampf(cam.fov * WIDE_FRUSTUM_SCALE * WIDE_FRAME_ZOOM, 1.0, 175.0))
			half_h = tan(fov_rad * 0.5) * safe_depth
		var half_w := half_h * aspect
		var nx := corner_cam.x / maxf(0.0001, half_w)
		var ny := corner_cam.y / maxf(0.0001, half_h)
		min_x = minf(min_x, nx)
		max_x = maxf(max_x, nx)
		min_y = minf(min_y, ny)
		max_y = maxf(max_y, ny)

	if not any_in_depth:
		return false
	return max_x >= -1.0 and min_x <= 1.0 and max_y >= -1.0 and min_y <= 1.0


func _estimate_tris(mi: MeshInstance3D) -> int:
	if mi.mesh == null:
		return 0
	var total := 0
	for s in range(mi.mesh.get_surface_count()):
		var arrays := mi.mesh.surface_get_arrays(s)
		if arrays.size() > Mesh.ARRAY_INDEX and arrays[Mesh.ARRAY_INDEX] != null:
			total += int((arrays[Mesh.ARRAY_INDEX] as PackedInt32Array).size() / 3)
		elif arrays.size() > Mesh.ARRAY_VERTEX and arrays[Mesh.ARRAY_VERTEX] != null:
			total += int((arrays[Mesh.ARRAY_VERTEX] as PackedVector3Array).size() / 3)
	return total


func _run_cull_analysis() -> void:
	var scene_path := String(_cfg["scene"]).strip_edges()
	if scene_path.is_empty():
		scene_path = String(ProjectSettings.get_setting("application/run/main_scene", ""))

	var report := {
		"ok": true,
		"harness": "cull_offscreen_3d",
		"read_only": true,
		"scene": scene_path,
		"margins": {
			"WIDE_FRUSTUM_SCALE": WIDE_FRUSTUM_SCALE,
			"WIDE_FRAME_ZOOM": WIDE_FRAME_ZOOM,
			"AABB_EXPAND": AABB_EXPAND,
		},
		"camera_count": 0,
		"total_meshes": 0,
		"visible_count": 0,
		"protected_count": 0,
		"culled_count": 0,
		"tris_total": 0,
		"tris_culled": 0,
		"tris_saved_pct": 0.0,
		"culled_instances": [],
		"protected_instances": [],
		"editor_key_remap": {},
		"zero_ref_mesh_resources": [],
	}

	if scene_path.is_empty() or not ResourceLoader.exists(scene_path):
		report["ok"] = false
		report["error"] = "Scene not found: %s" % scene_path
		_emit_and_quit(report)
		return

	var packed := ResourceLoader.load(scene_path) as PackedScene
	if packed == null:
		report["ok"] = false
		report["error"] = "Failed to load PackedScene: %s" % scene_path
		_emit_and_quit(report)
		return

	var inst := packed.instantiate()
	root.add_child(inst)
	await process_frame
	await process_frame

	var cameras: Array = []
	var meshes: Array = []
	_collect_typed(inst, cameras, meshes)
	report["camera_count"] = cameras.size()
	report["total_meshes"] = meshes.size()

	if cameras.is_empty():
		report["ok"] = false
		report["error"] = "No Camera3D found in scene; refusing to cull."
		inst.queue_free()
		_emit_and_quit(report)
		return

	var aspects: Array[float] = []
	for a in String(_cfg["aspects"]).split(",", false):
		aspects.append(maxf(0.25, float(a)))

	var protected_tokens := _build_protected_tokens()
	var kept_ref_counts: Dictionary = {}
	var all_mesh_resources: Dictionary = {}
	var new_index := 0

	for old_index in range(meshes.size()):
		var mi := meshes[old_index] as MeshInstance3D
		var rel_path := String(inst.get_path_to(mi))
		var tris := _estimate_tris(mi)
		report["tris_total"] = int(report["tris_total"]) + tris

		var res_path := mi.mesh.resource_path if mi.mesh != null else ""
		if not res_path.is_empty():
			all_mesh_resources[res_path] = true

		var prot_hit := _is_protected(mi.name, rel_path, protected_tokens)
		if not prot_hit.is_empty():
			report["protected_count"] = int(report["protected_count"]) + 1
			(report["protected_instances"] as Array).append({"path": rel_path, "rule": prot_hit, "tris": tris})
			(report["editor_key_remap"] as Dictionary)["piece#%d" % old_index] = "piece#%d" % new_index
			new_index += 1
			if not res_path.is_empty():
				kept_ref_counts[res_path] = int(kept_ref_counts.get(res_path, 0)) + 1
			continue

		var box := _world_aabb(mi)
		var is_vis := false
		for cam_any in cameras:
			var cam := cam_any as Camera3D
			for asp in aspects:
				if _aabb_visible_in_camera(box, cam, asp):
					is_vis = true
					break
			if is_vis:
				break

		if is_vis:
			report["visible_count"] = int(report["visible_count"]) + 1
			(report["editor_key_remap"] as Dictionary)["piece#%d" % old_index] = "piece#%d" % new_index
			new_index += 1
			if not res_path.is_empty():
				kept_ref_counts[res_path] = int(kept_ref_counts.get(res_path, 0)) + 1
		else:
			report["culled_count"] = int(report["culled_count"]) + 1
			report["tris_culled"] = int(report["tris_culled"]) + tris
			(report["culled_instances"] as Array).append({
				"old_key": "piece#%d" % old_index,
				"path": rel_path,
				"mesh_resource": res_path,
				"tris": tris,
			})

	for res_key in all_mesh_resources.keys():
		if int(kept_ref_counts.get(res_key, 0)) == 0:
			(report["zero_ref_mesh_resources"] as Array).append(res_key)

	if int(report["tris_total"]) > 0:
		report["tris_saved_pct"] = snappedf(100.0 * float(report["tris_culled"]) / float(report["tris_total"]), 0.01)

	inst.queue_free()
	await process_frame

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
