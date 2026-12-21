extends SceneTree
## Headless static script verifier for Godot 4.x projects.
## Recursively scans a project script root (default: res://scripts), loads every
## `.gd` file via ResourceLoader to trigger full parse/type/warning checks, prints
## a single JSON report line, and always exits via quit(0) or quit(1).
##
## Usage:
##   godot --headless --path <project_dir> --script <path_to>/check_scripts.gd
##   godot --headless --path <project_dir> --script <path_to>/check_scripts.gd -- --dir=res://scripts --allow-empty

const DEFAULT_SCAN_DIR := "res://scripts"


func _init() -> void:
	var started_ms: int = Time.get_ticks_msec()
	var scan_dir: String = DEFAULT_SCAN_DIR
	var allow_empty: bool = false
	var extra_dirs: Array[String] = []

	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--dir="):
			scan_dir = arg.substr(6).strip_edges()
		elif arg.begins_with("--extra-dir="):
			var extra: String = arg.substr(12).strip_edges()
			if not extra.is_empty():
				extra_dirs.append(extra)
		elif arg == "--allow-empty":
			allow_empty = true

	var roots: Array[String] = [scan_dir]
	for d in extra_dirs:
		if not roots.has(d):
			roots.append(d)

	var files: Array[String] = []
	var missing_roots: Array[String] = []
	for root_dir in roots:
		if not DirAccess.dir_exists_absolute(root_dir):
			missing_roots.append(root_dir)
			continue
		_collect_gd_files(root_dir, files)

	files.sort()

	var failed_files: Array[Dictionary] = []
	var checked_count: int = 0

	for path in files:
		checked_count += 1
		var res: Resource = ResourceLoader.load(path, "Script", ResourceLoader.CACHE_MODE_IGNORE)
		if res == null:
			failed_files.append({
				"path": path,
				"reason": "ResourceLoader.load returned null (parse, compile, or strict warning error)"
			})
			continue
		if not (res is Script):
			failed_files.append({
				"path": path,
				"reason": "Loaded resource is not a Script"
			})
			continue
		var script_res: Script = res as Script
		if not script_res.has_source_code() and script_res.get_path().ends_with(".gd"):
			failed_files.append({
				"path": path,
				"reason": "GDScript loaded with empty source code"
			})

	var ok: bool = failed_files.is_empty() and missing_roots.is_empty()
	if checked_count == 0 and not allow_empty:
		ok = false

	var report: Dictionary = {
		"ok": ok,
		"roots": roots,
		"missing_roots": missing_roots,
		"checked_count": checked_count,
		"failed_count": failed_files.size(),
		"failed_files": failed_files,
		"elapsed_ms": Time.get_ticks_msec() - started_ms,
	}

	print(JSON.stringify(report))
	quit(0 if ok else 1)


func _collect_gd_files(dir_path: String, out_files: Array[String]) -> void:
	if FileAccess.file_exists(dir_path.path_join(".gdignore")):
		return

	var dir: DirAccess = DirAccess.open(dir_path)
	if dir == null:
		return

	dir.list_dir_begin()
	var entry: String = dir.get_next()
	while not entry.is_empty():
		if entry == "." or entry == ".." or entry.begins_with("."):
			entry = dir.get_next()
			continue

		var full_path: String = dir_path.path_join(entry)
		if dir.current_is_dir():
			_collect_gd_files(full_path, out_files)
		elif entry.ends_with(".gd"):
			out_files.append(full_path)

		entry = dir.get_next()
	dir.list_dir_end()
