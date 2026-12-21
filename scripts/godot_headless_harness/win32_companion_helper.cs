// Zero-dependency Win32 Companion Helper for Godot/Desktop Idle & Widget Games.
// Compiles in ~1 second with the built-in Windows .NET Framework C# compiler:
//   csc.exe /nologo /optimize+ /out:win32_companion_helper.exe win32_companion_helper.cs
//
// Protocol: JSON lines over stdin/stdout (no localhost socket, no firewall prompt).
// Guarantees zero orphan processes via OpenProcess(SYNCHRONIZE) + WaitForSingleObject
// watching `--parent-pid <pid>`.

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;

namespace GamesAcademy.Win32Companion
{
    internal static class Native
    {
        public const uint SYNCHRONIZE = 0x00100000;
        public const uint INFINITE = 0xFFFFFFFF;
        public const uint MONITOR_DEFAULTTONEAREST = 0x00000002;
        public const int WM_HOTKEY = 0x0312;
        public const int WM_QUIT = 0x0012;
        public const int WM_APP_REGISTER_HOTKEY = 0x8001;
        public const int WM_APP_UNREGISTER_HOTKEY = 0x8002;

        public const uint MOD_ALT = 0x0001;
        public const uint MOD_CONTROL = 0x0002;
        public const uint MOD_SHIFT = 0x0004;
        public const uint MOD_WIN = 0x0008;
        public const uint MOD_NOREPEAT = 0x4000;

        [StructLayout(LayoutKind.Sequential)]
        public struct LASTINPUTINFO
        {
            public uint cbSize;
            public uint dwTime;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct RECT
        {
            public int Left;
            public int Top;
            public int Right;
            public int Bottom;
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        public struct MONITORINFOEX
        {
            public int cbSize;
            public RECT rcMonitor;
            public RECT rcWork;
            public uint dwFlags;
            [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 32)]
            public string szDevice;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct POINT
        {
            public int X;
            public int Y;
        }

        [StructLayout(LayoutKind.Sequential)]
        public struct MSG
        {
            public IntPtr hwnd;
            public uint message;
            public UIntPtr wParam;
            public IntPtr lParam;
            public uint time;
            public POINT pt;
        }

        public delegate bool MonitorEnumProc(IntPtr hMonitor, IntPtr hdcMonitor, ref RECT lprcMonitor, IntPtr dwData);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern IntPtr OpenProcess(uint dwDesiredAccess, bool bInheritHandle, int dwProcessId);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern uint WaitForSingleObject(IntPtr hHandle, uint dwMilliseconds);

        [DllImport("kernel32.dll", SetLastError = true)]
        public static extern bool CloseHandle(IntPtr hObject);

        [DllImport("kernel32.dll")]
        public static extern uint GetCurrentThreadId();

        [DllImport("user32.dll")]
        public static extern bool GetLastInputInfo(ref LASTINPUTINFO plii);

        [DllImport("user32.dll")]
        public static extern IntPtr GetForegroundWindow();

        [DllImport("user32.dll")]
        public static extern bool GetWindowRect(IntPtr hWnd, out RECT lpRect);

        [DllImport("user32.dll")]
        public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint lpdwProcessId);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetWindowText(IntPtr hWnd, StringBuilder lpString, int nMaxCount);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern int GetClassName(IntPtr hWnd, StringBuilder lpClassName, int nMaxCount);

        [DllImport("user32.dll")]
        public static extern IntPtr MonitorFromWindow(IntPtr hwnd, uint dwFlags);

        [DllImport("user32.dll", CharSet = CharSet.Unicode)]
        public static extern bool GetMonitorInfo(IntPtr hMonitor, ref MONITORINFOEX lpmi);

        [DllImport("user32.dll")]
        public static extern bool EnumDisplayMonitors(IntPtr hdc, IntPtr lprcClip, MonitorEnumProc lpfnEnum, IntPtr dwData);

        [DllImport("user32.dll", SetLastError = true)]
        public static extern bool RegisterHotKey(IntPtr hWnd, int id, uint fsModifiers, uint vk);

        [DllImport("user32.dll", SetLastError = true)]
        public static extern bool UnregisterHotKey(IntPtr hWnd, int id);

        [DllImport("user32.dll")]
        public static extern int GetMessage(out MSG lpMsg, IntPtr hWnd, uint wMsgFilterMin, uint wMsgFilterMax);

        [DllImport("user32.dll")]
        public static extern bool PostThreadMessage(uint idThread, uint msg, UIntPtr wParam, IntPtr lParam);
    }

    internal static class JsonMini
    {
        public static string Escape(string s)
        {
            if (string.IsNullOrEmpty(s)) return "";
            var sb = new StringBuilder(s.Length + 8);
            for (int i = 0; i < s.Length; i++)
            {
                char c = s[i];
                switch (c)
                {
                    case '\\': sb.Append("\\\\"); break;
                    case '"': sb.Append("\\\""); break;
                    case '\n': sb.Append("\\n"); break;
                    case '\r': sb.Append("\\r"); break;
                    case '\t': sb.Append("\\t"); break;
                    default:
                        if (c < 0x20) sb.AppendFormat(CultureInfo.InvariantCulture, "\\u{0:x4}", (int)c);
                        else sb.Append(c);
                        break;
                }
            }
            return sb.ToString();
        }

        public static string ExtractString(string json, string key)
        {
            string pattern = "\"" + key + "\"";
            int idx = json.IndexOf(pattern, StringComparison.Ordinal);
            if (idx < 0) return null;
            int colon = json.IndexOf(':', idx + pattern.Length);
            if (colon < 0) return null;
            int q1 = json.IndexOf('"', colon + 1);
            if (q1 < 0) return null;
            var sb = new StringBuilder();
            for (int i = q1 + 1; i < json.Length; i++)
            {
                char c = json[i];
                if (c == '\\' && i + 1 < json.Length)
                {
                    sb.Append(json[++i]);
                }
                else if (c == '"')
                {
                    return sb.ToString();
                }
                else
                {
                    sb.Append(c);
                }
            }
            return null;
        }

        public static int ExtractInt(string json, string key, int fallback)
        {
            string pattern = "\"" + key + "\"";
            int idx = json.IndexOf(pattern, StringComparison.Ordinal);
            if (idx < 0) return fallback;
            int colon = json.IndexOf(':', idx + pattern.Length);
            if (colon < 0) return fallback;
            int i = colon + 1;
            while (i < json.Length && (json[i] == ' ' || json[i] == '\t')) i++;
            int start = i;
            if (i < json.Length && json[i] == '-') i++;
            while (i < json.Length && char.IsDigit(json[i])) i++;
            if (i == start) return fallback;
            int val;
            return int.TryParse(json.Substring(start, i - start), NumberStyles.Integer, CultureInfo.InvariantCulture, out val)
                ? val : fallback;
        }
    }

    internal static class Program
    {
        private static readonly object StdoutLock = new object();
        private static readonly HashSet<int> RegisteredHotkeys = new HashSet<int>();
        private static volatile uint _hotkeyThreadId;
        private static readonly ManualResetEventSlim HotkeyThreadReady = new ManualResetEventSlim(false);
        private static volatile bool _running = true;

        private static void WriteLineJson(string json)
        {
            lock (StdoutLock)
            {
                Console.Out.WriteLine(json);
                Console.Out.Flush();
            }
        }

        private static void StartParentWatchdog(int parentPid)
        {
            var t = new Thread(() =>
            {
                IntPtr handle = Native.OpenProcess(Native.SYNCHRONIZE, false, parentPid);
                if (handle == IntPtr.Zero)
                {
                    Environment.Exit(0);
                    return;
                }
                try
                {
                    Native.WaitForSingleObject(handle, Native.INFINITE);
                }
                finally
                {
                    Native.CloseHandle(handle);
                }
                Environment.Exit(0);
            });
            t.IsBackground = true;
            t.Name = "ParentPidWatchdog";
            t.Start();
        }

        private static void StartHotkeyLoop()
        {
            var t = new Thread(() =>
            {
                _hotkeyThreadId = Native.GetCurrentThreadId();
                Native.MSG msg;
                // Force creation of the thread message queue before signaling ready.
                Native.PostThreadMessage(_hotkeyThreadId, 0, UIntPtr.Zero, IntPtr.Zero);
                HotkeyThreadReady.Set();

                while (_running && Native.GetMessage(out msg, IntPtr.Zero, 0, 0) > 0)
                {
                    if (msg.message == Native.WM_HOTKEY)
                    {
                        int id = (int)msg.wParam.ToUInt64();
                        WriteLineJson("{\"event\":\"hotkey\",\"id\":" + id.ToString(CultureInfo.InvariantCulture) + "}");
                    }
                    else if (msg.message == Native.WM_APP_REGISTER_HOTKEY)
                    {
                        int id = (int)msg.wParam.ToUInt64();
                        long packed = msg.lParam.ToInt64();
                        uint mods = (uint)((packed >> 16) & 0xFFFF);
                        uint vk = (uint)(packed & 0xFFFF);
                        bool ok = Native.RegisterHotKey(IntPtr.Zero, id, mods | Native.MOD_NOREPEAT, vk);
                        if (ok) RegisteredHotkeys.Add(id);
                        WriteLineJson("{\"event\":\"hotkey_registered\",\"id\":" + id + ",\"ok\":" + (ok ? "true" : "false") + "}");
                    }
                    else if (msg.message == Native.WM_APP_UNREGISTER_HOTKEY)
                    {
                        int id = (int)msg.wParam.ToUInt64();
                        bool ok = Native.UnregisterHotKey(IntPtr.Zero, id);
                        RegisteredHotkeys.Remove(id);
                        WriteLineJson("{\"event\":\"hotkey_unregistered\",\"id\":" + id + ",\"ok\":" + (ok ? "true" : "false") + "}");
                    }
                }

                foreach (int id in RegisteredHotkeys)
                {
                    Native.UnregisterHotKey(IntPtr.Zero, id);
                }
            });
            t.IsBackground = true;
            t.Name = "HotkeyPump";
            t.Start();
            HotkeyThreadReady.Wait(2000);
        }

        private static uint GetIdleMs()
        {
            var info = new Native.LASTINPUTINFO();
            info.cbSize = (uint)Marshal.SizeOf(typeof(Native.LASTINPUTINFO));
            if (!Native.GetLastInputInfo(ref info)) return 0;
            uint now = unchecked((uint)Environment.TickCount);
            return unchecked(now - info.dwTime);
        }

        private static string BuildStateJson()
        {
            uint idleMs = GetIdleMs();
            IntPtr fg = Native.GetForegroundWindow();
            bool isFullscreen = false;
            uint fgPid = 0;
            string title = "";
            string cls = "";

            if (fg != IntPtr.Zero)
            {
                Native.GetWindowThreadProcessId(fg, out fgPid);
                var titleSb = new StringBuilder(256);
                Native.GetWindowText(fg, titleSb, titleSb.Capacity);
                title = titleSb.ToString();

                var clsSb = new StringBuilder(128);
                Native.GetClassName(fg, clsSb, clsSb.Capacity);
                cls = clsSb.ToString();

                bool isDesktopShell = (cls == "Progman" || cls == "WorkerW" || cls == "Shell_TrayWnd");
                Native.RECT winRect;
                if (!isDesktopShell && Native.GetWindowRect(fg, out winRect))
                {
                    IntPtr hMon = Native.MonitorFromWindow(fg, Native.MONITOR_DEFAULTTONEAREST);
                    var mi = new Native.MONITORINFOEX();
                    mi.cbSize = Marshal.SizeOf(typeof(Native.MONITORINFOEX));
                    if (Native.GetMonitorInfo(hMon, ref mi))
                    {
                        isFullscreen =
                            winRect.Left <= mi.rcMonitor.Left &&
                            winRect.Top <= mi.rcMonitor.Top &&
                            winRect.Right >= mi.rcMonitor.Right &&
                            winRect.Bottom >= mi.rcMonitor.Bottom;
                    }
                }
            }

            return string.Format(
                CultureInfo.InvariantCulture,
                "{{\"event\":\"state\",\"idle_ms\":{0},\"is_fullscreen\":{1},\"fg_pid\":{2},\"fg_class\":\"{3}\",\"fg_title\":\"{4}\"}}",
                idleMs,
                isFullscreen ? "true" : "false",
                fgPid,
                JsonMini.Escape(cls),
                JsonMini.Escape(title)
            );
        }

        private static string BuildMonitorsJson()
        {
            var items = new List<string>();
            Native.EnumDisplayMonitors(IntPtr.Zero, IntPtr.Zero, (IntPtr hMon, IntPtr hdc, ref Native.RECT rc, IntPtr data) =>
            {
                var mi = new Native.MONITORINFOEX();
                mi.cbSize = Marshal.SizeOf(typeof(Native.MONITORINFOEX));
                if (Native.GetMonitorInfo(hMon, ref mi))
                {
                    bool primary = (mi.dwFlags & 1) != 0;
                    items.Add(string.Format(
                        CultureInfo.InvariantCulture,
                        "{{\"device\":\"{0}\",\"primary\":{1},\"x\":{2},\"y\":{3},\"w\":{4},\"h\":{5},\"work_x\":{6},\"work_y\":{7},\"work_w\":{8},\"work_h\":{9}}}",
                        JsonMini.Escape(mi.szDevice),
                        primary ? "true" : "false",
                        mi.rcMonitor.Left,
                        mi.rcMonitor.Top,
                        mi.rcMonitor.Right - mi.rcMonitor.Left,
                        mi.rcMonitor.Bottom - mi.rcMonitor.Top,
                        mi.rcWork.Left,
                        mi.rcWork.Top,
                        mi.rcWork.Right - mi.rcWork.Left,
                        mi.rcWork.Bottom - mi.rcWork.Top
                    ));
                }
                return true;
            }, IntPtr.Zero);

            return "{\"event\":\"monitors\",\"items\":[" + string.Join(",", items.ToArray()) + "]}";
        }

        private static int Main(string[] args)
        {
            Console.InputEncoding = Encoding.UTF8;
            Console.OutputEncoding = Encoding.UTF8;

            int parentPid = -1;
            int pollMs = 0;

            for (int i = 0; i < args.Length; i++)
            {
                if (args[i] == "--parent-pid" && i + 1 < args.Length)
                {
                    int.TryParse(args[++i], NumberStyles.Integer, CultureInfo.InvariantCulture, out parentPid);
                }
                else if (args[i] == "--poll-ms" && i + 1 < args.Length)
                {
                    int.TryParse(args[++i], NumberStyles.Integer, CultureInfo.InvariantCulture, out pollMs);
                }
                else if (args[i] == "--once")
                {
                    WriteLineJson(BuildStateJson());
                    return 0;
                }
            }

            if (parentPid > 0)
            {
                StartParentWatchdog(parentPid);
            }

            StartHotkeyLoop();
            WriteLineJson("{\"event\":\"ready\",\"pid\":" + Process.GetCurrentProcess().Id.ToString(CultureInfo.InvariantCulture) + "}");

            if (pollMs >= 250)
            {
                var pollThread = new Thread(() =>
                {
                    while (_running)
                    {
                        WriteLineJson(BuildStateJson());
                        Thread.Sleep(pollMs);
                    }
                });
                pollThread.IsBackground = true;
                pollThread.Start();
            }

            string line;
            while (_running && (line = Console.In.ReadLine()) != null)
            {
                line = line.Trim();
                if (line.Length == 0) continue;

                string cmd = JsonMini.ExtractString(line, "cmd") ?? "";
                switch (cmd)
                {
                    case "ping":
                        WriteLineJson("{\"event\":\"pong\"}");
                        break;
                    case "poll":
                        WriteLineJson(BuildStateJson());
                        break;
                    case "get_monitors":
                        WriteLineJson(BuildMonitorsJson());
                        break;
                    case "register_hotkey":
                    {
                        int id = JsonMini.ExtractInt(line, "id", 1);
                        int mods = JsonMini.ExtractInt(line, "mods", (int)(Native.MOD_CONTROL | Native.MOD_ALT));
                        int vk = JsonMini.ExtractInt(line, "vk", 0x44); // 'D'
                        IntPtr packed = new IntPtr(((mods & 0xFFFF) << 16) | (vk & 0xFFFF));
                        Native.PostThreadMessage(_hotkeyThreadId, Native.WM_APP_REGISTER_HOTKEY, (UIntPtr)(uint)id, packed);
                        break;
                    }
                    case "unregister_hotkey":
                    {
                        int id = JsonMini.ExtractInt(line, "id", 1);
                        Native.PostThreadMessage(_hotkeyThreadId, Native.WM_APP_UNREGISTER_HOTKEY, (UIntPtr)(uint)id, IntPtr.Zero);
                        break;
                    }
                    case "quit":
                        _running = false;
                        break;
                    default:
                        WriteLineJson("{\"event\":\"error\",\"message\":\"unknown_cmd\",\"cmd\":\"" + JsonMini.Escape(cmd) + "\"}");
                        break;
                }
            }

            _running = false;
            if (_hotkeyThreadId != 0)
            {
                Native.PostThreadMessage(_hotkeyThreadId, Native.WM_QUIT, UIntPtr.Zero, IntPtr.Zero);
            }
            return 0;
        }
    }
}
