"""KeyboardMaster — 本地键盘使用热力统计（Windows，仅 Python 标准库）。

只保存「每天每个按键被按下的次数」与每日总次数，不记录顺序、文本或窗口信息。
后台常驻统计；界面是 ui/index.html，由本机 127.0.0.1 提供并用 Edge 应用窗口打开。

    pythonw keyboard_master.py              启动统计并打开界面（已在运行则只打开界面）
    pythonw keyboard_master.py --background 仅后台统计（开机自启使用）
    python  keyboard_master.py --quit       停止后台统计
    python  keyboard_master.py --no-autostart 取消开机自启
"""

from __future__ import annotations

import ctypes
import json
import os
import subprocess
import sys
import threading
import urllib.request
import webbrowser
from ctypes import wintypes
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP = "KeyboardMaster"
HOST, PORT = "127.0.0.1", 47816
URL = f"http://{HOST}:{PORT}/"
# Everything lives next to the program (works for the script now and a packaged exe later).
FROZEN = getattr(sys, "frozen", False)
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR))
UI_DIR = BUNDLE_DIR / "ui"  # bundled inside the exe when packaged
ICON_FILE = BUNDLE_DIR / "assets" / "icon.ico"
USER_DATA_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP
WINDOW_PROFILE = USER_DATA_DIR / "webview"  # WebView2 cache, not stats
LAYOUTS = {"61", "64", "68", "82", "84", "87", "98", "100", "104", "108"}
FLUSH_SECONDS = 15
STATIC = {"/": "index.html", "/index.html": "index.html",
          "/icon.png": "icon.png", "/favicon.ico": "icon.png",
          "/fonts/source-serif-4-latin.woff2": "fonts/source-serif-4-latin.woff2"}
MIME = {".html": "text/html; charset=utf-8", ".woff2": "font/woff2", ".png": "image/png"}


def resolve_data_file(app_dir: Path = APP_DIR, user_dir: Path = USER_DATA_DIR) -> Path:
    """Use portable ./data/stats.json when a sibling data folder exists; otherwise %LOCALAPPDATA%."""
    portable = app_dir / "data"
    return (portable / "stats.json") if portable.is_dir() else (user_dir / "stats.json")


DATA_FILE = resolve_data_file()


class Store:
    """Per-day totals and per-virtual-key counters, nothing else."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or DATA_FILE
        self.lock = threading.Lock()
        self.days: dict[str, dict] = {}
        self.layout = "68"
        self.dirty = False
        try:
            data = json.loads(self.path.read_text("utf-8"))
            if isinstance(data.get("days"), dict):
                self.days = data["days"]
            if str(data.get("layout")) in LAYOUTS:
                self.layout = str(data["layout"])
        except (OSError, ValueError, AttributeError):
            pass

    def add(self, vk: int) -> None:
        day = date.today().isoformat()
        with self.lock:
            bucket = self.days.get(day)
            if bucket is None:
                bucket = self.days[day] = {"total": 0, "keys": {}}
            bucket["total"] = bucket.get("total", 0) + 1
            keys = bucket.setdefault("keys", {})
            code = str(vk)
            keys[code] = keys.get(code, 0) + 1
            self.dirty = True

    def set_layout(self, layout: str) -> None:
        if layout in LAYOUTS:
            with self.lock:
                self.layout, self.dirty = layout, True

    def snapshot(self) -> bytes:
        with self.lock:
            return json.dumps({"today": date.today().isoformat(), "layout": self.layout, "days": self.days},
                              separators=(",", ":")).encode()

    def flush(self) -> None:
        with self.lock:
            if not self.dirty:
                return
            payload = json.dumps({"version": 1, "layout": self.layout, "days": self.days}, separators=(",", ":"))
            self.dirty = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(payload, "utf-8")
            os.replace(tmp, self.path)
        except OSError:
            self.dirty = True


STORE = Store()


# ---------------------------------------------------------------- raw input listener
RIM_TYPEKEYBOARD = 1
RID_INPUT = 0x10000003
RIDEV_INPUTSINK = 0x00000100
WM_INPUT = 0x00FF
RI_KEY_BREAK, RI_KEY_E0, RI_KEY_E1 = 0x01, 0x02, 0x04
HWND_MESSAGE = wintypes.HWND(-3)

# Numpad keys with NumLock off arrive as navigation VKs without the E0 flag.
NUMPAD_NAV = {0x2D: 0x60, 0x23: 0x61, 0x28: 0x62, 0x22: 0x63, 0x25: 0x64, 0x0C: 0x65,
              0x27: 0x66, 0x24: 0x67, 0x26: 0x68, 0x21: 0x69, 0x2E: 0x6E}

LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", wintypes.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
                ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE), ("hIcon", wintypes.HANDLE),
                ("hCursor", wintypes.HANDLE), ("hbrBackground", wintypes.HANDLE),
                ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR)]


class RAWINPUTDEVICE(ctypes.Structure):
    _fields_ = [("usUsagePage", wintypes.USHORT), ("usUsage", wintypes.USHORT),
                ("dwFlags", wintypes.DWORD), ("hwndTarget", wintypes.HWND)]


class RAWINPUTHEADER(ctypes.Structure):
    _fields_ = [("dwType", wintypes.DWORD), ("dwSize", wintypes.DWORD),
                ("hDevice", wintypes.HANDLE), ("wParam", wintypes.WPARAM)]


class RAWKEYBOARD(ctypes.Structure):
    _fields_ = [("MakeCode", wintypes.USHORT), ("Flags", wintypes.USHORT), ("Reserved", wintypes.USHORT),
                ("VKey", wintypes.USHORT), ("Message", wintypes.UINT), ("ExtraInformation", wintypes.ULONG)]


class RAWINPUT_KB(ctypes.Structure):
    _fields_ = [("header", RAWINPUTHEADER), ("keyboard", RAWKEYBOARD)]


def normalize(vk: int, scan: int, flags: int) -> int:
    e0 = bool(flags & RI_KEY_E0)
    if flags & RI_KEY_E1:
        return 0x13  # Pause
    if vk == 0x10:
        return 0xA1 if scan == 0x36 else 0xA0
    if vk == 0x11:
        return 0xA3 if e0 else 0xA2
    if vk == 0x12:
        return 0xA5 if e0 else 0xA4
    if vk == 0x0D and e0:
        return 0x6C  # numpad Enter
    if not e0 and vk in NUMPAD_NAV:
        return NUMPAD_NAV[vk]
    return vk


def run_hook() -> None:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
    user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.DefWindowProcW.restype = LRESULT
    user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
    user32.RegisterClassW.restype = wintypes.ATOM
    user32.CreateWindowExW.argtypes = [
        wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.RegisterRawInputDevices.argtypes = [ctypes.POINTER(RAWINPUTDEVICE), wintypes.UINT, wintypes.UINT]
    user32.RegisterRawInputDevices.restype = wintypes.BOOL
    user32.GetRawInputData.argtypes = [
        wintypes.HANDLE, wintypes.UINT, ctypes.c_void_p, ctypes.POINTER(wintypes.UINT), wintypes.UINT,
    ]
    user32.GetRawInputData.restype = wintypes.UINT
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = LRESULT

    pressed: set[int] = set()  # only to ignore auto-repeat while a key is held
    raw = RAWINPUT_KB()
    header_size = ctypes.sizeof(RAWINPUTHEADER)

    def wndproc(hwnd, msg, wparam, lparam):
        if msg == WM_INPUT:
            size = wintypes.UINT(ctypes.sizeof(raw))
            res = user32.GetRawInputData(
                wintypes.HANDLE(lparam), RID_INPUT, ctypes.byref(raw), ctypes.byref(size), header_size
            )
            if res != 0xFFFFFFFF and raw.header.dwType == RIM_TYPEKEYBOARD and raw.header.hDevice:
                kb = raw.keyboard
                if kb.VKey != 0xFF:
                    vk = normalize(kb.VKey, kb.MakeCode, kb.Flags)
                    if kb.Flags & RI_KEY_BREAK:
                        pressed.discard(vk)
                    elif vk not in pressed:
                        pressed.add(vk)
                        STORE.add(vk)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    cb = WNDPROC(wndproc)
    hinst = kernel32.GetModuleHandleW(None)
    wc = WNDCLASSW(lpfnWndProc=cb, hInstance=hinst, lpszClassName="KeyboardMasterRawInput")
    user32.RegisterClassW(ctypes.byref(wc))
    hwnd = user32.CreateWindowExW(0, wc.lpszClassName, "", 0, 0, 0, 0, 0, HWND_MESSAGE, None, hinst, None)
    if not hwnd:
        return
    rid = RAWINPUTDEVICE(1, 6, RIDEV_INPUTSINK, hwnd)  # Generic Desktop / Keyboard, background sink
    if not user32.RegisterRawInputDevices(ctypes.byref(rid), 1, ctypes.sizeof(rid)):
        return
    msg = wintypes.MSG()
    while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        user32.DispatchMessageW(ctypes.byref(msg))


# ---------------------------------------------------------------- local server
class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_args) -> None:
        pass

    def reply(self, code: int, body: bytes = b"", ctype: str = "text/plain") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path in STATIC:
            file = UI_DIR / STATIC[self.path]
            self.reply(200, file.read_bytes(), MIME[file.suffix])
        elif self.path == "/api/stats":
            self.reply(200, STORE.snapshot(), "application/json")
        else:
            self.reply(404)

    def do_POST(self) -> None:
        origin = self.headers.get("Origin")
        if origin and origin.rstrip("/") != URL.rstrip("/"):
            return self.reply(403)
        length = min(int(self.headers.get("Content-Length") or 0), 1024)
        body = self.rfile.read(length)
        if self.path == "/api/layout":
            try:
                STORE.set_layout(str(json.loads(body).get("layout")))
            except (ValueError, AttributeError):
                return self.reply(400)
            STORE.flush()
            self.reply(204)
        elif self.path == "/api/quit":
            self.reply(204)
            threading.Thread(target=self.server.shutdown, daemon=True).start()
        else:
            self.reply(404)


class Server(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows reuse would let a second instance bind the same port
    daemon_threads = True


# ---------------------------------------------------------------- window & autostart
def focus_existing_window() -> bool:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    found: list[int] = []
    title_buf = ctypes.create_unicode_buffer(128)

    def cb(hwnd, _lp):
        if user32.IsWindowVisible(hwnd):
            user32.GetWindowTextW(hwnd, title_buf, 128)
            t = title_buf.value
            if t == APP or t.startswith(APP + " - "):
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(enum_proc(cb), 0)
    if not found:
        return False
    hwnd = found[0]
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    user32.SetForegroundWindow(hwnd)
    return True


def style_frameless_hwnd(hwnd: int) -> None:
    """Apply Windows 11 native rounded corners and remove harsh dark outline."""
    try:
        dwm = ctypes.WinDLL("dwmapi")
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        # DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2
        val = ctypes.c_int(2)
        dwm.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(val), 4)
        # DWMWA_BORDER_COLOR = 34, DWMWA_COLOR_NONE = 0xFFFFFFFE (removes dark frame outline)
        none_color = ctypes.c_uint(0xFFFFFFFE)
        dwm.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(none_color), 4)
    except Exception:
        pass


def run_ui() -> None:
    """Open a clean native frameless WebView2 window (falls back to Edge if pywebview absent)."""
    if focus_existing_window():
        return
    try:
        import webview  # type: ignore
    except ImportError:
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            exe = Path(base or "") / "Microsoft" / "Edge" / "Application" / "msedge.exe"
            if base and exe.exists():
                subprocess.Popen([
                    str(exe), f"--app={URL}", f"--user-data-dir={WINDOW_PROFILE}",
                    "--window-size=1160,780", "--no-first-run", "--no-default-browser-check",
                    "--disable-extensions", "--disable-background-mode", "--new-window",
                ])
                return
        webbrowser.open(URL)
        return

    holder: list = []

    class WindowApi:
        def minimize(self) -> None:
            if holder:
                holder[0].minimize()

        def close(self) -> None:
            if holder:
                holder[0].destroy()

    win = webview.create_window(
        APP,
        URL,
        js_api=WindowApi(),
        width=1160,
        height=780,
        min_size=(980, 680),
        resizable=True,
        frameless=True,
        easy_drag=False,
        shadow=True,
        background_color="#F4F1EA",
    )
    holder.append(win)

    def on_shown() -> None:
        try:
            hwnd = int(win.native.Handle.ToInt64())
            style_frameless_hwnd(hwnd)
        except Exception:
            pass

    win.events.shown += on_shown
    WINDOW_PROFILE.mkdir(parents=True, exist_ok=True)
    icon_arg = str(ICON_FILE) if ICON_FILE.exists() else None
    webview.start(gui="edgechromium", private_mode=False, storage_path=str(WINDOW_PROFILE), icon=icon_arg)


def open_window() -> None:
    if focus_existing_window():
        return
    cmd = [str(Path(sys.executable).resolve()), "--ui"] if FROZEN else [sys.executable, str(Path(__file__).resolve()), "--ui"]
    subprocess.Popen(cmd)


def set_autostart(enabled: bool) -> None:
    import winreg
    run_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if FROZEN:
        command = f'"{Path(sys.executable).resolve()}" --background'
    else:
        command = f'"{pythonw if pythonw.exists() else sys.executable}" "{Path(__file__).resolve()}" --background'
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, run_key, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, APP, 0, winreg.REG_SZ, command)
            else:
                winreg.DeleteValue(key, APP)
    except OSError:
        pass


def main(argv: list[str]) -> None:
    if sys.platform != "win32":
        sys.exit("KeyboardMaster 仅支持 Windows。")
    if "--no-autostart" in argv:
        set_autostart(False)
        return
    if "--ui" in argv:
        run_ui()
        return
    if "--quit" in argv:
        try:
            urllib.request.urlopen(urllib.request.Request(URL + "api/quit", method="POST"), timeout=2)
        except OSError:
            pass
        return

    background = "--background" in argv
    try:
        server = Server((HOST, PORT), Handler)
    except OSError:  # already running: just show the window directly
        if not background:
            run_ui()
        return

    set_autostart(True)
    threading.Thread(target=run_hook, daemon=True).start()
    stop = threading.Event()

    def flusher() -> None:
        while not stop.wait(FLUSH_SECONDS):
            STORE.flush()

    threading.Thread(target=flusher, daemon=True).start()
    if not background:
        open_window()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        STORE.flush()


if __name__ == "__main__":
    main(sys.argv[1:])
