---
name: gsk-desktop-companion-win32
chapter: "02_core_framework"
description: Implements a native multi-window desktop idle, widget, or pet companion architecture in Godot 4.8+ using unembedded transparent SubWindows (embed_subwindows=false, WINDOW_FLAG_NO_FOCUS) paired with a zero-localhost C# Win32 P/Invoke helper compiled via csc.exe in 1 second. Provides global hotkeys, user idle tracking, fullscreen work-app auto-quiet, multi-monitor EDID off-screen rescue, and guaranteed 21ms orphan-free exit via OpenProcess(SYNCHRONIZE). Use only for desktop companion, taskbar strip, or overlay games.
---

# Desktop Companion & Win32 Native Bridge (`gsk-desktop-companion-win32`)

## Chapter & Gate Contract

- **Chapter:** `02_core_framework` (Architecture & Vertical Slice — specialized Desktop Companion track).
- **Entry Prerequisites:** Project scaffold (`gsk-engine-scaffold`) and deterministic `SimWorld` (`gsk-headless-sim-core`) with `SaveService` (`gsk-atomic-save`).
- **Exit Gate:** Bottom desktop strip renders transparently above the taskbar without stealing focus from user applications (`WINDOW_FLAG_NO_FOCUS`), drawer `SubWindow` opens/closes cleanly on demand, `win32_companion_helper.cs` compiles cleanly with zero external NuGet dependencies, communicates over stdin/stdout JSON lines (zero localhost sockets/ports), and exits within `< 100ms` (typical `~21ms`) with `0` orphan processes when the main game terminates or is killed.

## 3-Tier Execution Adapter

Resolve the local Godot runtime before configuring the multi-window desktop shell:

```bash
python adapters/detect_env.py --capability godot --json
```

| Tier | Detection Result | Desktop Companion Execution Strategy |
|---|---|---|
| **Tier A** | `provider: "work_suite_godot"` | Compiles `scripts/godot_headless_harness/win32_companion_helper.cs` via Windows `.NET Framework` `csc.exe` (`~1s`, `~20 KB` executable) and pairs it with local Godot 4.8+ `OS.execute_with_pipe`. |
| **Tier B** | `provider: "path_godot"` | Same Win32 C# helper on Windows; on macOS/Linux falls back to Godot `DisplayServer` screen-rect polling without Win32 P/Invoke (degrading global hotkeys gracefully). |
| **Tier C** | `provider: "web_html5_fallback"` | Desktop companion overlays require native OS windowing; Tier C runs only the in-browser simulation sandbox preview with a clear notice that taskbar strip mode requires a native build. |

## Step-by-Step Procedure

### 1. Configure Multi-Window Unembedded SubWindows in `project.godot`

Desktop companion games must stay unobtrusive at the bottom of the screen while expanding a rich management drawer (inventory, upgrades, skills) only when clicked. Configure `project.godot`:

```ini
[display]
window/size/transparent=true
window/size/borderless=true
window/size/always_on_top=true
window/per_pixel_transparency/allowed=true
window/subwindows/embed_subwindows=false
```

Setting `embed_subwindows = false` lets child `Window` nodes spawn as genuine independent OS windows—so the compact bottom strip stays anchored above the taskbar while the detail drawer floats cleanly above it without enlarging the main transparent hit-region across the entire screen.

### 2. Design the 2-Window Strip + On-Demand Drawer Architecture

Structure `scripts/services/window_service.gd` around two distinct native windows:
- **Window 1 — Persistent Bottom Strip (Main Window):**
  - Flags: `WINDOW_FLAG_BORDERLESS = true`, `WINDOW_FLAG_TRANSPARENT = true`, `WINDOW_FLAG_ALWAYS_ON_TOP = true`, `WINDOW_FLAG_NO_FOCUS = true`.
  - Positioned flush with the active monitor's `work_area` bottom edge (`work_y + work_h - strip_height`) so it never overlaps the Windows taskbar.
  - Uses tight mouse-passthrough polygons (`DisplayServer.window_set_mouse_passthrough`) so empty sky/transparent margins pass clicks directly through to the user's IDE, browser, or spreadsheet.
- **Window 2 — On-Demand Drawer (`Window` SubWindow):**
  - Created with `visible = false`, `borderless = true`, `transparent = true`, `always_on_top = true`.
  - Shown only when the user clicks the companion icon or triggers the global hotkey; positioned anchored directly above the strip and clamped inside the current monitor's `work_area`.
  - Auto-hides on `ESC`, focus loss (when unpinned), or toggle hotkey.

### 3. Compile & Pair the Zero-Localhost C# P/Invoke Helper

Use the canonical helper at `scripts/godot_headless_harness/win32_companion_helper.cs` (copy into your game's `tools/` folder and bundle the compiled `.exe` next to your exported desktop binary). Compile in `~1` second with built-in Windows `.NET Framework 4.x`:

```powershell
& "$env:WINDIR\Microsoft.NET\Framework64\v4.0.30319\csc.exe" /nologo /optimize+ /out:bin\win32_companion_helper.exe tools\win32_companion_helper.cs
```

Why this architecture beats local HTTP/WebSocket daemons:
- **Zero localhost ports:** No `127.0.0.1` server, no port conflicts, and zero Windows Firewall security popups.
- **Zero NuGet/SDK bloat:** Compiles to a `~10–20 KB` native-speed executable using only the OS-bundled CLR.
- **Pipe-based JSON lines:** Godot launches it via `OS.execute_with_pipe(helper_path, ["--parent-pid", str(OS.get_process_id()), "--poll-ms", "1000"])` and exchanges UTF-8 JSON lines cleanly:

#### JSON-Line Protocol (`win32_companion_helper.cs`)

| Direction | Message Payload | Purpose |
|---|---|---|
| `stdout` (boot) | `{"event":"ready","pid":1234}` | Confirms helper loop & parent watchdog are active |
| `stdin` -> `stdout` | `{"cmd":"ping"}` -> `{"event":"pong"}` | Lightweight pipe liveness check |
| `stdin` -> `stdout` | `{"cmd":"poll"}` -> `{"event":"state","idle_ms":410,"is_fullscreen":false,...}` | Queries user idle time & foreground fullscreen state |
| `stdin` -> `stdout` | `{"cmd":"get_monitors"}` -> `{"event":"monitors","items":[...]}` | Returns active display bounds & taskbar-free `work_area` |
| `stdin` -> `stdout` | `{"cmd":"register_hotkey","id":1,"mods":3,"vk":68}` | Registers global `RegisterHotKey` (`Ctrl+Alt+D` with `MOD_NOREPEAT`) |
| `stdout` (async) | `{"event":"hotkey","id":1}` | Fired immediately when user triggers the global hotkey |
| `stdin` | `{"cmd":"quit"}` | Clean shutdown (unregisters hotkeys & exits `0`) |

#### Minimal Godot Pipe Client (`window_service.gd`)

```gdscript
var _pipe: Dictionary = {}
var _stdio: FileAccess = null

func start_helper(helper_exe: String) -> bool:
	var args: PackedStringArray = [
		"--parent-pid", str(OS.get_process_id()),
		"--poll-ms", "1000"
	]
	_pipe = OS.execute_with_pipe(helper_exe, args, false)
	if _pipe.is_empty():
		return false
	_stdio = _pipe.get("stdio")
	send_cmd({"cmd": "get_monitors"})
	send_cmd({"cmd": "register_hotkey", "id": 1, "mods": 3, "vk": 0x44})
	return true

func send_cmd(payload: Dictionary) -> void:
	if _stdio == null:
		return
	_stdio.store_line(JSON.stringify(payload))
	_stdio.flush()

func shutdown_helper() -> void:
	send_cmd({"cmd": "quit"})
	_stdio = null
```

### 4. Enforce Zero Orphan Processes via `OpenProcess(SYNCHRONIZE)`

Desktop helpers frequently become zombie background processes if the main game crashes or is force-terminated from Task Manager. `win32_companion_helper.cs` solves this at the OS kernel level:
- Accepts `--parent-pid <godot_pid>`.
- Spawns a background watchdog thread calling `OpenProcess(SYNCHRONIZE, false, parentPid)` followed by blocking `WaitForSingleObject(handle, INFINITE)`.
- The instant the Godot process exits (gracefully or via crash/`taskkill /F`), the kernel signals the process handle and the helper executes `Environment.Exit(0)` in `~21ms` with zero polling overhead.

### 5. Implement User-Respectful Desktop Behaviors

Consume the JSON event stream from `win32_companion_helper.exe` inside `window_service.gd`:
1. **Global Hotkey (`RegisterHotKey`):** Send `{"cmd":"register_hotkey","id":1,"mods":3,"vk":68}` (e.g., `Ctrl+Alt+D`) to summon or hide the companion drawer from any application.
2. **Active/Idle Awareness (`GetLastInputInfo`):** Read `idle_ms` to shift the companion into subtle rest animations when the user is AFK (`idle_ms > 300000`) or grant passive focus bonuses without interrupting active work.
3. **Fullscreen Work-App / Game Auto-Quiet:** When `is_fullscreen == true` (excluding desktop shell classes `Progman`, `WorkerW`, `Shell_TrayWnd`), automatically hide or drop `always_on_top` and mute non-critical audio so the companion never intrudes over presentations, movies, or full-screen games.
4. **Multi-Monitor EDID Off-Screen Rescue:** On startup and `get_monitors` updates, verify the saved `(x, y)` strip coordinates intersect at least one active monitor's `work_area`. If an external monitor was unplugged (EDID topology change), clamp immediately back to the primary monitor's bottom `work_area` so the strip is never lost off-screen.

## Verification Gate

Verify both helper compilation and process-lifecycle hygiene:

1. **Compile Check:** Run `csc.exe /nologo /optimize+ /out:<scratch>/win32_companion_helper.exe scripts/godot_headless_harness/win32_companion_helper.cs` — must exit `0` with `0` warnings and produce a `< 40 KB` binary.
2. **Protocol Smoke Check:** Run `win32_companion_helper.exe --once` — must emit valid JSON containing `"event":"state"`, `"idle_ms"`, and `"is_fullscreen"` and exit `0`.
3. **Zero-Orphan Watchdog Test:** Launch `win32_companion_helper.exe --parent-pid <temp_child_pid>`, terminate `<temp_child_pid>`, and confirm the helper exits automatically within `< 200ms` (leaving `0` running helper processes).
4. **Zero-Socket Check:** Confirm the helper opens `0` listening TCP/UDP ports (`netstat`) and triggers no firewall prompt.
5. **Focus & Off-Screen Check:** Verify the Godot main strip starts with `WINDOW_FLAG_NO_FOCUS`, does not steal keyboard focus from an active editor, and snaps back to primary `work_area` when seeded with invalid coordinates `(-9999, -9999)`.

## Lessons

| Pitfall / Failure Mode | Root Cause | Concrete Guardrail |
|---|---|---|
| Companion window vanishes completely after user unplugs a second monitor | Saved `(x, y)` coordinates pointed to a disconnected display rect. | Query `get_monitors` on startup and clamp coordinates into an active monitor's `work_area` (EDID rescue). |
| Companion steals typing focus every time a popup or tooltip refreshes | Main strip lacked `WINDOW_FLAG_NO_FOCUS` or called `grab_focus()` on update. | Set `WINDOW_FLAG_NO_FOCUS = true` on the strip and reserve focus strictly for user-invoked drawer clicks. |
| Helper `.exe` lingers in Task Manager after the game crashes | Parent-child IPC relied only on sending a `"quit"` command during normal shutdown. | Always pass `--parent-pid` so `OpenProcess(SYNCHRONIZE)` + `WaitForSingleObject` kills the helper in ~21ms on any exit. |
| Windows Firewall alert scares players on first launch | Helper communicated with Godot over a localhost HTTP or WebSocket port. | Communicate exclusively over `OS.execute_with_pipe` stdin/stdout JSON lines with zero network sockets. |
| Desktop companion blocks fullscreen PowerPoint slides or AAA games | `WINDOW_FLAG_ALWAYS_ON_TOP` remained active unconditionally. | Monitor `is_fullscreen` from `GetForegroundWindow` vs `GetMonitorInfo` and auto-quiet whenever another app goes fullscreen. |
| Invisible transparent border around the bottom strip blocks taskbar or IDE clicks | Full window rect intercepted pointer events instead of passing through alpha regions. | Update `DisplayServer.window_set_mouse_passthrough()` to tight convex polygons around visible interactive strips only. |
