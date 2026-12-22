extends SceneTree
## Games Academy Headless Data & Asset Manifest Contract Checker (Godot 4.x).
##
## Validates that:
##   1. Every JSON file under res://data/ (recursively) parses cleanly.
##   2. If res://assets/asset_manifest.json exists, it parses cleanly and every
##      referenced asset path resolves to a real file inside res://.
##
## Writes a structured report to qa/data_contracts.json and always exits via
## quit(0 if ok else 1).
##
## Example invocation:
##   godot --headless --path . --script scripts/godot_headless_harness/check_data_contracts.gd -- \
##     --data-dir=res://data --manifest=res://assets/asset_manifest.json --out=qa/data_contracts.json

const PATH_KEYS := [
	"path",
	"file",
	"texture",
	"sprite",
	"model",
	"scene",
	"audio",
	"icon",
	"atlas",
	"mesh",
	"font",
	"shader",
	"resource",
	"source_asset",
]

var _cfg := {
	"data_dir": "res://data",
	"manifest": "res://assets/asset_manifest.json",
	"out_file": "qa/data_contracts.json",
}


func _init() -> void:
	var started_ms := Time.get_ticks_msec()
	_parse_args()

	var data_dir := String(_cfg["data_dir"])
	var manifest_path := String(_cfg["manifest"])
	var json_files: Array[String] = []
	var parse_errors: Array[Dictionary] = []
	var missing_assets: Array[Dictionary] = []

	var data_dir_exists := DirAccess.dir_exists_absolute(data_dir)
	if data_dir_exists:
		_collect_json_files(data_dir, json_files)
		json_files.sort()

	for jf in json_files:
		var err := _validate_json_file(jf)
		if not err.is_empty():
			parse_errors.append(err)

	var manifest_checked := false
	var manifest_paths_checked := 0
	if FileAccess.file_exists(manifest_path):
		manifest_checked = true
		var raw := FileAccess.get_file_as_string(manifest_path)
		var parser := JSON.new()
		var rc := parser.parse(raw)
		if rc != OK:
			parse_errors.append({
				"file": manifest_path,
				"line": parser.get_error_line(),
				"error": parser.get_error_message(),
			})
		else:
			var extracted: Array[Dictionary] = []
			_extract_manifest_paths(parser.data, "", extracted)
			for item in extracted:
				manifest_paths_checked += 1
				var raw_ref := String(item["raw_path"])
				var resolved := _resolve_asset_path(raw_ref)
				if resolved.is_empty():
					missing_assets.append({
						"manifest": manifest_path,
						"location": String(item["location"]),
						"path": raw_ref,
						"reason": "file_not_found_in_res",
					})

	var ok := parse_errors.is_empty() and missing_assets.is_empty()
	var report := {
		"ok": ok,
		"harness": "check_data_contracts",
		"data_dir": data_dir,
		"data_dir_exists": data_dir_exists,
		"data_json_checked": json_files.size(),
		"manifest_path": manifest_path,
		"manifest_checked": manifest_checked,
		"manifest_paths_checked": manifest_paths_checked,
		"parse_error_count": parse_errors.size(),
		"parse_errors": parse_errors,
		"missing_asset_count": missing_assets.size(),
		"missing_assets": missing_assets,
		"elapsed_ms": Time.get_ticks_msec() - started_ms,
	}

	var out_abs := ProjectSettings.globalize_path(String(_cfg["out_file"]))
	DirAccess.make_dir_recursive_absolute(out_abs.get_base_dir())
	var fh := FileAccess.open(out_abs, FileAccess.WRITE)
	if fh != null:
		fh.store_string(JSON.stringify(report, "  "))
		fh.close()
	report["report_file"] = out_abs

	print(JSON.stringify(report))
	quit(0 if ok else 1)


func _parse_args() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--data-dir="):
			_cfg["data_dir"] = arg.substr(11).strip_edges()
		elif arg.begins_with("--manifest="):
			_cfg["manifest"] = arg.substr(11).strip_edges()
		elif arg.begins_with("--out="):
			_cfg["out_file"] = arg.substr(6).strip_edges()


func _collect_json_files(dir_path: String, out_files: Array[String]) -> void:
	if FileAccess.file_exists(dir_path.path_join(".gdignore")):
		return
	var dir := DirAccess.open(dir_path)
	if dir == null:
		return
	dir.list_dir_begin()
	var entry := dir.get_next()
	while not entry.is_empty():
		if entry == "." or entry == ".." or entry.begins_with("."):
			entry = dir.get_next()
			continue
		var full_path := dir_path.path_join(entry)
		if dir.current_is_dir():
			_collect_json_files(full_path, out_files)
		elif entry.to_lower().ends_with(".json"):
			out_files.append(full_path)
		entry = dir.get_next()
	dir.list_dir_end()


func _validate_json_file(res_path: String) -> Dictionary:
	if not FileAccess.file_exists(res_path):
		return {"file": res_path, "line": 0, "error": "file_unreadable"}
	var txt := FileAccess.get_file_as_string(res_path)
	var parser := JSON.new()
	var rc := parser.parse(txt)
	if rc != OK:
		return {
			"file": res_path,
			"line": parser.get_error_line(),
			"error": parser.get_error_message(),
		}
	return {}


func _extract_manifest_paths(node: Variant, loc: String, out: Array[Dictionary]) -> void:
	if node is Dictionary:
		var d := node as Dictionary
		for key_any in d.keys():
			var key := String(key_any)
			var val: Variant = d[key_any]
			var child_loc := "%s.%s" % [loc, key] if not loc.is_empty() else key
			if val is String:
				var s := String(val).strip_edges()
				if s.is_empty():
					continue
				if key.to_lower() in PATH_KEYS or s.begins_with("res://") or s.begins_with("assets/") or s.begins_with("data/"):
					if not s.begins_with("http://") and not s.begins_with("https://"):
						out.append({"location": child_loc, "raw_path": s})
			elif val is Dictionary or val is Array:
				_extract_manifest_paths(val, child_loc, out)
	elif node is Array:
		var arr := node as Array
		for idx in range(arr.size()):
			var item: Variant = arr[idx]
			var child_loc := "%s[%d]" % [loc, idx]
			if item is String:
				var s := String(item).strip_edges()
				if s.begins_with("res://") or s.begins_with("assets/") or s.begins_with("data/"):
					out.append({"location": child_loc, "raw_path": s})
			elif item is Dictionary or item is Array:
				_extract_manifest_paths(item, child_loc, out)


func _resolve_asset_path(raw_ref: String) -> String:
	var cleaned := raw_ref.replace("\\", "/").strip_edges()
	var candidates: Array[String] = []
	if cleaned.begins_with("res://"):
		candidates.append(cleaned)
	else:
		var trimmed := cleaned.trim_prefix("./").trim_prefix("/")
		candidates.append("res://" + trimmed)
		if not trimmed.begins_with("assets/"):
			candidates.append("res://assets/" + trimmed)
	for cand in candidates:
		if FileAccess.file_exists(cand) or ResourceLoader.exists(cand):
			return cand
	return ""
