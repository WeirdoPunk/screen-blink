# -*- coding: utf-8 -*-
"""
眨眼 (screen-blink) — 多屏幕「眨眼」黑幕工具 (Windows 10/11, 零依赖纯 Win32 ctypes)

屏幕上下黑幕向中间合拢 → 完全遮盖停留 → 退回两侧打开，模拟人眨眼。

功能
  · 多屏幕: -m all / 0,2 / primary / DISPLAY2 (--list 看编号)
  · 完全遮盖时长 --hold (秒) · 眨眼间隙 --gap (秒) · --jitter 间隙抖动
  · 合拢/张开滑动时长 --close-t / --open-t · 遮罩不透明度 --opacity (1-255)
  · 点击穿透 (WS_EX_TRANSPARENT) · 不抢焦点 · 不进任务栏/Alt-Tab
  · F9 暂停/恢复 · F10 退出 (pythonw 无控制台也可用)
  · --demo 眨 3 次自动退出 (自检)
  · --ui / 双击 exe: tkinter 控制面板, 滑杆实时热更新参数
  · 参数持久化: 注册表 HKCU\Software\Blink (无 JSON 文件;
    旧版 blink_config.json 存在时一次性导入)

示例
  眨眼.exe                    (双击 exe: 控制面板)
  python blink.py --ui          (脚本模式打开面板)
  python blink.py --list
  python blink.py -m 0,2 --hold 0.8 --gap 4 --jitter 0.3
  pythonw blink.py             (静默运行; F10 退出)
"""
import argparse
import ctypes
import json
import os
import random
import subprocess
import sys
import time
import winreg
from ctypes import wintypes as wt

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

# ───────────────────────── win32 常量 ─────────────────────────
WS_POPUP           = 0x80000000
WS_EX_TRANSPARENT  = 0x00000020
WS_EX_TOPMOST      = 0x00000008
WS_EX_TOOLWINDOW   = 0x00000080
WS_EX_NOACTIVATE   = 0x08000000
WS_EX_LAYERED      = 0x00080000
LWA_ALPHA          = 0x00000002
SWP_NOACTIVATE     = 0x00000010
SWP_NOSENDCHANGING = 0x00000400
SW_SHOWNOACTIVATE  = 4
WM_PAINT           = 0x0000000F
WM_ERASEBKGND      = 0x00000014
WM_HOTKEY          = 0x00000312
PM_REMOVE          = 0x00000001
MOD_NOREPEAT       = 0x4000
VK_F9, VK_F10      = 0x78, 0x79
HK_PAUSE, HK_QUIT  = 1, 2
MONITORINFOF_PRIMARY = 1

# ───────────────────────── 结构体 ─────────────────────────
class RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG),
                ("right", wt.LONG), ("bottom", wt.LONG)]


class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.DWORD), ("rcMonitor", RECT), ("rcWork", RECT),
                ("dwFlags", wt.DWORD), ("szDevice", wt.WCHAR * 32)]


class PAINTSTRUCT(ctypes.Structure):
    _fields_ = [("hdc", wt.HDC), ("fErase", wt.BOOL), ("rcPaint", RECT),
                ("fRestore", wt.BOOL), ("fIncUpdate", wt.BOOL),
                ("rgbReserved", wt.BYTE * 32)]


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [("cbSize", wt.UINT), ("style", wt.UINT),
                ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", wt.DWORD),
                ("hInstance", wt.HANDLE), ("hIcon", wt.HANDLE),
                ("hCursor", wt.HANDLE), ("hbrBackground", wt.HANDLE),
                ("lpszMenuName", wt.LPCWSTR), ("lpszClassName", wt.LPCWSTR),
                ("hIconSm", wt.HANDLE)]


class MSG(ctypes.Structure):
    _fields_ = [("hwnd", wt.HWND), ("message", wt.UINT), ("wParam", wt.WPARAM),
                ("lParam", wt.LPARAM), ("time", wt.DWORD),
                ("x", wt.LONG), ("y", wt.LONG)]


class POINT(ctypes.Structure):
    _fields_ = [("x", wt.LONG), ("y", wt.LONG)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wt.HWND, wt.UINT,
                             wt.WPARAM, wt.LPARAM)
MONITORENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HDC, wt.HANDLE,
                                     ctypes.POINTER(RECT), wt.LPARAM)

# ───────────────────────── 函数签名 ─────────────────────────
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = wt.HANDLE
user32.EnumDisplayMonitors.argtypes = [wt.HDC, wt.HANDLE, ctypes.c_void_p, wt.LPARAM]
user32.GetMonitorInfoW.argtypes = [wt.HANDLE, ctypes.POINTER(MONITORINFOEXW)]
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wt.WORD
user32.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD,
                                   wt.INT, wt.INT, wt.INT, wt.INT,
                                   wt.HWND, wt.HANDLE, wt.HANDLE, ctypes.c_void_p]
user32.CreateWindowExW.restype = wt.HWND
user32.ShowWindow.argtypes = [wt.HWND, ctypes.c_int]
user32.SetLayeredWindowAttributes.argtypes = [wt.HWND, wt.DWORD, wt.BYTE, wt.DWORD]
user32.SetWindowPos.argtypes = [wt.HWND, wt.HWND, wt.INT, wt.INT,
                                wt.INT, wt.INT, wt.UINT]
user32.RegisterHotKey.argtypes = [wt.HWND, wt.WORD, wt.UINT, wt.UINT]
user32.RegisterHotKey.restype = wt.BOOL
user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND,
                                wt.UINT, wt.UINT, wt.UINT]
user32.PeekMessageW.restype = wt.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DefWindowProcW.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.BeginPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.BeginPaint.restype = wt.HDC
user32.EndPaint.argtypes = [wt.HWND, ctypes.POINTER(PAINTSTRUCT)]
user32.GetClientRect.argtypes = [wt.HWND, ctypes.POINTER(RECT)]
user32.DestroyWindow.argtypes = [wt.HWND]
user32.MonitorFromPoint.argtypes = [ctypes.POINTER(POINT), wt.DWORD]
user32.MonitorFromPoint.restype = wt.HANDLE
gdi32.CreateSolidBrush.argtypes = [wt.DWORD]
user32.FillRect.argtypes = [wt.HDC, ctypes.POINTER(RECT), wt.HANDLE]  # Win11: FillRect 在 user32 不在 gdi32


def _dpi_aware():
    """Per-Monitor-V2 DPI 感知: RECT 拿到物理像素, 混合缩放屏也准"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


_dpi_aware()

# ───────────────────────── 全局状态 ─────────────────────────
_monitors = []        # [(left, top, right, bottom, device, primary)]
_monproc_ref = None   # 回调保活
_procs_ref = []       # WNDPROC 保活
_black = None         # 黑色画刷
_hinst = None
_bars = []            # [{hwnd, side, x, w, h, mon_t, mon_b}]
_msg_hwnd = None
_paused = False
_running = True
_hotkeys = {HK_PAUSE: "pause", HK_QUIT: "quit"}


def log(msg):
    """pythonw 下 stdout 为 None, 安全打印"""
    if sys.stdout is not None:
        try:
            print(msg, flush=True)
        except Exception:
            pass


def smoothstep(t):
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return t * t * (3.0 - 2.0 * t)


# ───────────────────────── 屏幕枚举 ─────────────────────────
def _collect(hdc, hmon, rc, lp):
    """回调里的 hmon 经 ctypes 转换会丢(=0), 几何用 LPRECT(可靠),
    句柄改用 MonitorFromPoint(矩形中心) 反查 → GetMonitorInfoW 拿设备名/主屏标志"""
    r = rc.contents
    pt = POINT((r.left + r.right) // 2, (r.top + r.bottom) // 2)
    hm = user32.MonitorFromPoint(ctypes.byref(pt), 2)  # MONITOR_DEFAULTTONEAREST
    dev, prim = "", False
    if hm:
        mi = MONITORINFOEXW()
        mi.cbSize = ctypes.sizeof(mi)
        if user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
            dev = mi.szDevice
            prim = bool(mi.dwFlags & MONITORINFOF_PRIMARY)
    _monitors.append((r.left, r.top, r.right, r.bottom, dev, prim))
    return True


def enum_monitors():
    global _monproc_ref
    _monproc_ref = MONITORENUMPROC(_collect)
    user32.EnumDisplayMonitors(None, None, _monproc_ref, 0)
    return _monitors


def select_monitors(spec):
    spec = str(spec) if spec is not None else "all"
    spec = spec.strip()
    n = len(_monitors)
    if spec.lower() in ("", "none", "off"):
        return []                      # 全不勾: 无生效屏幕, 引擎空转待命
    if spec.lower() in ("all", "*"):
        return list(range(n))
    if spec.lower() in ("primary", "main"):
        idx = [i for i, m in enumerate(_monitors) if m[5]]
        return idx or ([0] if n else [])
    idxs = []
    for part in spec.replace(";", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if part.lstrip("#").isdigit():
            idxs.append(int(part.lstrip("#")))
        else:  # 按设备名匹配, 如 DISPLAY2
            needle = part.upper().replace("\\\\.\\", "").replace("\\\\?\\", "")
            for i, m in enumerate(_monitors):
                if needle and needle in m[4].upper().replace("\\\\.\\", ""):
                    idxs.append(i)
    valid = sorted({i for i in idxs if 0 <= i < n})
    for i in idxs:
        if not (0 <= i < n):
            log(f"⚠ 屏幕编号 {i} 超出范围 (0-{n - 1}), 已跳过")
    return valid


# ───────────────────────── 窗口 ─────────────────────────
def _wndproc(hwnd, msg, wp, lp):
    global _paused, _running
    if msg == WM_ERASEBKGND:
        return 1
    if msg == WM_PAINT:
        ps = PAINTSTRUCT()
        hdc = user32.BeginPaint(hwnd, ctypes.byref(ps))
        rc = RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rc))
        user32.FillRect(hdc, ctypes.byref(rc), _black)
        user32.EndPaint(hwnd, ctypes.byref(ps))
        return 0
    if msg == WM_HOTKEY:
        act = _hotkeys.get(int(wp) & 0xFFFF)
        if act == "pause":
            _paused = not _paused
            log("⏸ 已暂停 (F9 恢复)" if _paused else "▶ 已恢复")
        elif act == "quit":
            _running = False
        return 0
    return user32.DefWindowProcW(hwnd, msg, wp, lp)


def register_class():
    global _black, _hinst
    proc = WNDPROC(_wndproc)
    _procs_ref.append(proc)
    _black = gdi32.CreateSolidBrush(0x000000)
    _hinst = kernel32.GetModuleHandleW(None)
    wc = WNDCLASSEXW()
    wc.cbSize = ctypes.sizeof(wc)
    wc.lpfnWndProc = ctypes.cast(proc, ctypes.c_void_p)
    wc.hInstance = _hinst
    wc.lpszClassName = "ScreenBlinkWindow"
    if not user32.RegisterClassExW(ctypes.byref(wc)):
        sys.exit(f"RegisterClassExW failed: err={ctypes.get_last_error()}")
    return "ScreenBlinkWindow"


EX_STYLE = (WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_LAYERED
            | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE)


def create_bars(cls, sel, opacity):
    """每块屏幕两条黑幕: 上半/下半, 初始停在屏幕外"""
    for i in sel:
        l, t, r, b, dev, _ = _monitors[i]
        w = r - l
        hh_top = (b - t) // 2
        hh_bot = (b - t) - hh_top
        for side, hh, y0 in (("top", hh_top, t - hh_top),
                             ("bot", hh_bot, b)):
            hwnd = user32.CreateWindowExW(EX_STYLE, cls, "blinkbar", WS_POPUP,
                                          l, y0, w, hh,
                                          None, None, _hinst, None)
            if not hwnd:
                sys.exit(f"CreateWindowExW failed: err={ctypes.get_last_error()}")
            user32.SetLayeredWindowAttributes(hwnd, 0, opacity, LWA_ALPHA)
            user32.SetWindowPos(hwnd, None, l, y0, w, hh,
                                SWP_NOACTIVATE | SWP_NOSENDCHANGING)
            user32.ShowWindow(hwnd, SW_SHOWNOACTIVATE)
            _bars.append({"hwnd": hwnd, "side": side, "x": l, "w": w, "h": hh,
                          "mon_t": t, "mon_b": b})


def apply_coverage(e):
    """e=0 全开(屏外) → e=1 完全合拢(各占半屏)"""
    flag = SWP_NOACTIVATE | SWP_NOSENDCHANGING
    for bar in _bars:
        if bar["side"] == "top":
            y = bar["mon_t"] - int(bar["h"] * (1.0 - e))
        else:
            y = bar["mon_b"] - int(bar["h"] * e)
        user32.SetWindowPos(bar["hwnd"], None, bar["x"], y,
                            bar["w"], bar["h"], flag)


# ───────────────────────── 时间轴 ─────────────────────────
def coverage(el, phases):
    t = 0.0
    for name, dur in phases:
        if el < t + dur:
            u = (el - t) / dur if dur > 0 else 1.0
            if name == "close":
                return smoothstep(u)
            if name == "hold":
                return 1.0
            if name == "open":
                return 1.0 - smoothstep(u)
            return 0.0
        t += dur
    return 0.0


def main_loop(cfg, demo=False):
    global _msg_hwnd, _running   # 下方有赋值, 不声明 global 会被编译成局部变量
    phases = [("close", cfg["close_t"]), ("hold", cfg["hold"]),
              ("open", cfg["open_t"]), ("gap", cfg["gap"])]

    def gap_dur():
        j = cfg["jitter"]
        if j > 0:
            return max(0.2, cfg["gap"] * (1 + random.uniform(-j, j)))
        return cfg["gap"]

    total = sum(d for _, d in phases)
    cycle_start = time.perf_counter()
    last_e = 0.0
    n = 1
    paused_at = None
    next_poll = time.perf_counter() + 0.4
    log(f"#{n} 眨眼 · 遮盖 {cfg['hold']:.2f}s / 间隙 {phases[-1][1]:.2f}s")

    while _running:
        msg = MSG()
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_REMOVE):
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        now = time.perf_counter()
        if now >= next_poll:
            next_poll = now + 0.4
            if poll_config(cfg):
                log("⚙ 配置热更新 (UI 滑杆)")
        if _paused:
            if paused_at is None:
                paused_at = now
            time.sleep(0.02)
            continue
        if paused_at is not None:
            cycle_start += now - paused_at
            paused_at = None

        el = now - cycle_start
        if el >= total:
            if demo and n >= 3:
                _running = False
                continue
            n += 1
            phases[0] = ("close", cfg["close_t"])
            phases[1] = ("hold", cfg["hold"])
            phases[2] = ("open", cfg["open_t"])
            gap = gap_dur()
            phases[-1] = ("gap", gap)
            total = sum(d for _, d in phases)
            cycle_start = now
            el = 0.0
            log(f"#{n} 眨眼 · 遮盖 {cfg['hold']:.2f}s / 间隙 {gap:.2f}s")

        e = coverage(el, phases)
        if abs(e - last_e) > 0.003:
            apply_coverage(e)
            last_e = e
        time.sleep(0.008)


def cleanup():
    for bar in _bars:
        user32.DestroyWindow(bar["hwnd"])
    if _msg_hwnd:
        user32.DestroyWindow(_msg_hwnd)


# ───────────────────────── 配置 (UI 联动 · 注册表) ─────────────────────────
DEFAULT_CFG = {"hold": 0.6, "gap": 5.0, "close_t": 0.13, "open_t": 0.20,
               "opacity": 255, "jitter": 0.0, "monitors": "all"}
REG_PATH = r"Software\Blink"
REG_KEYS = ("hold", "gap", "close_t", "open_t", "opacity", "jitter", "monitors")


def app_dir():
    if getattr(sys, "frozen", False):          # PyInstaller 打包后
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def config_path():
    """旧版 JSON 路径 — 仅用于一次性导入"""
    return os.path.join(app_dir(), "blink_config.json")


def _reg_read():
    """读注册表全部配置值 (HKCU\\Software\\Blink), 返回字符串 dict"""
    out = {}
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH)
    except OSError:
        return out
    try:
        for name in REG_KEYS:
            try:
                v, _ = winreg.QueryValueEx(k, name)
                out[name] = str(v)
            except OSError:
                pass
    finally:
        winreg.CloseKey(k)
    return out


def save_config(data):
    """写注册表 (全部 REG_SZ 字符串)"""
    k = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, REG_PATH,
                           0, winreg.KEY_WRITE | winreg.KEY_SET_VALUE)
    try:
        for name in REG_KEYS:
            if name in data:
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, str(data[name]))
    finally:
        winreg.CloseKey(k)


def load_config():
    """注册表优先; 注册表为空且 exe 旁有旧版 blink_config.json → 一次性导入"""
    out = _reg_read()
    if not out:
        try:
            with open(config_path(), encoding="utf-8") as f:
                data = json.load(f)
            out = {k: str(data[k]) for k in REG_KEYS if k in data}
            if out:
                save_config(out)
        except Exception:
            pass
    return out


def poll_config(cfg):
    """注册表值变化时热应用 时间/不透明度 (monitors 变化需重启, 由 UI 负责)"""
    new = _reg_read()
    changed = False
    for k in ("hold", "gap", "close_t", "open_t", "jitter"):
        if k in new:
            try:
                v = max(0.0, float(new[k]))
            except (TypeError, ValueError):
                continue
            if v != cfg[k]:
                cfg[k] = v
                changed = True
    if "opacity" in new:
        try:
            v = max(1, min(255, int(new["opacity"])))
        except (TypeError, ValueError):
            v = None
        if v and v != cfg["opacity"]:
            cfg["opacity"] = v
            for bar in _bars:
                user32.SetLayeredWindowAttributes(bar["hwnd"], 0, v, LWA_ALPHA)
            changed = True
    return changed


# ───────────────────────── 控制面板 (tkinter UI) ─────────────────────────
def run_ui():
    """--ui / 双击 exe: 控制面板. 滑杆实时写注册表 HKCU\\Software\\Blink,
    引擎子进程 0.4s 轮询热更新; 屏幕选择变化 → 先存注册表再重启子进程"""
    import tkinter as tk
    from tkinter import ttk

    enum_monitors()
    mons = list(_monitors)
    cfg = dict(DEFAULT_CFG)
    cfg.update(load_config())

    BG, CARD = "#1e1e24", "#26262d"
    FG, MUT, ACC, GRN, LINE = "#ececf1", "#8f8f9c", "#7c8cf8", "#4ade80", "#33333c"

    root = tk.Tk()
    root.title("眨眼")
    root.resizable(False, False)
    root.configure(bg=BG)
    root.columnconfigure(0, weight=1)
    try:
        root.iconbitmap(os.path.join(app_dir(), "blink.ico"))
    except Exception:
        pass
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure("Horizontal.TScale", background=BG, troughcolor="#34343e",
                 bordercolor=BG, lightcolor=ACC, darkcolor=ACC)

    child = {"p": None, "mons": str(cfg["monitors"])}
    write_job = [None]

    def status(text, color=MUT):
        status_lbl.config(text=text, fg=color)

    # ── 页眉 ──
    hdr = tk.Frame(root, bg=BG)
    hdr.grid(row=0, column=0, sticky="ew", padx=16, pady=(14, 2))
    tk.Label(hdr, text="眨眼", bg=BG, fg=FG,
             font=("Microsoft YaHei", 17, "bold")).pack(side="left")
    tk.Label(hdr, text="BLINK", bg=BG, fg=ACC,
             font=("Consolas", 10, "bold")).pack(side="left", padx=(10, 0), pady=(10, 0))
    tk.Label(hdr, text=f"{len(mons)} 块屏幕", bg=BG, fg=MUT,
             font=("Microsoft YaHei", 9)).pack(side="right", pady=(10, 0))

    # ── 生效屏幕 ──
    sec1 = tk.Frame(root, bg=CARD, highlightbackground=LINE, highlightthickness=1)
    sec1.grid(row=1, column=0, sticky="ew", padx=14, pady=(10, 5))
    h1 = tk.Frame(sec1, bg=CARD)
    h1.pack(fill="x", padx=12, pady=(9, 3))
    tk.Label(h1, text="生效屏幕", bg=CARD, fg=FG,
             font=("Microsoft YaHei", 10, "bold")).pack(side="left")
    tk.Label(h1, text="改动即写配置并重启引擎", bg=CARD, fg=MUT,
             font=("Microsoft YaHei", 8)).pack(side="left", padx=(8, 0), pady=(2, 0))

    var_mon = []
    # 初始勾选状态从配置读: all / none / 索引 / 设备名
    spec0 = str(cfg.get("monitors", "all")).strip()
    low0 = spec0.lower()
    sel0 = None
    if low0 not in ("all", "*"):
        sel0 = set()
        if low0 not in ("", "none", "off"):
            for tok in spec0.replace(";", ",").split(","):
                tok = tok.strip()
                if not tok:
                    continue
                if tok.lstrip("#").isdigit():
                    sel0.add(str(int(tok.lstrip("#"))))
                else:
                    for i, m in enumerate(mons):
                        if tok.upper() and tok.upper() in (m[4] or "").upper():
                            sel0.add(str(i))

    def mon_spec():
        idxs = [str(i) for i, v in enumerate(var_mon) if v.get()]
        if len(idxs) == len(mons):
            return "all"
        return ",".join(idxs)          # 空串 = 全不勾

    for i, (l, t, r, b, dev, prim) in enumerate(mons):
        v = tk.IntVar(value=0 if (sel0 is not None and str(i) not in sel0) else 1)
        var_mon.append(v)
        star = "  ★主屏" if prim else ""
        tk.Checkbutton(sec1, text=f"[{i}]  {dev or f'MON#{i}'}   {r - l}×{b - t}{star}",
                       variable=v, bg=CARD, fg=FG, selectcolor=ACC,
                       activebackground=CARD, activeforeground=FG, bd=0,
                       highlightthickness=0, font=("Consolas", 9),
                       command=lambda: on_mon_change()).pack(anchor="w", padx=10)

    def toggle_all():
        target = 0 if all(v.get() for v in var_mon) else 1
        for v in var_mon:
            v.set(target)
        on_mon_change()

    tk.Button(h1, text="全选 / 全不选", command=toggle_all, bd=0, relief="flat",
              bg=CARD, fg=MUT, activebackground=CARD, activeforeground=FG,
              font=("Microsoft YaHei", 8), cursor="hand2",
              highlightthickness=0).pack(side="right")

    # ── 参数 ──
    sec2 = tk.Frame(root, bg=CARD, highlightbackground=LINE, highlightthickness=1)
    sec2.grid(row=2, column=0, sticky="ew", padx=14, pady=5)
    tk.Label(sec2, text="参数", bg=CARD, fg=FG, font=("Microsoft YaHei", 10, "bold"),
             anchor="w").pack(fill="x", padx=12, pady=(9, 3))
    frm = tk.Frame(sec2, bg=CARD)
    frm.pack(fill="x", padx=12, pady=(0, 10))
    rows = [
        ("hold",    "遮盖时长", 0.1, 5.0,  0.05, "{:.2f}s"),
        ("gap",     "眨眼间隙", 0.5, 60.0, 0.5,  "{:.1f}s"),
        ("close_t", "合拢滑动", 0.05, 1.5, 0.05, "{:.2f}s"),
        ("open_t",  "张开滑动", 0.05, 1.5, 0.05, "{:.2f}s"),
        ("opacity", "不透明度", 30, 255,   1,    "{:.0f}"),
        ("jitter",  "间隙抖动", 0.0, 0.5,  0.05, "±{:.0%}"),
    ]
    sliders = {}
    for j, (key, label, lo, hi, step, fmt) in enumerate(rows):
        tk.Label(frm, text=label, bg=CARD, fg=FG, font=("Microsoft YaHei", 9),
                 width=8, anchor="w").grid(row=j, column=0, sticky="w", pady=3)
        var = tk.DoubleVar(value=float(cfg[key]))
        lbl = tk.Label(frm, text=fmt.format(float(cfg[key])), bg=CARD, fg=ACC,
                       font=("Consolas", 9), width=7, anchor="e")
        sc = ttk.Scale(frm, from_=lo, to=hi, variable=var,
                       command=lambda v, _l=lbl, _f=fmt: _l.config(text=_f.format(float(v))))
        sc.grid(row=j, column=1, sticky="ew", padx=(0, 6))
        lbl.grid(row=j, column=2, sticky="e")
        var.trace_add("write", lambda *_a: on_change())
        sliders[key] = var
    frm.grid_columnconfigure(1, weight=1)

    # ── 状态 + 按钮 ──
    status_lbl = tk.Label(root, text="⏹ 未启动", bg=BG, fg=MUT,
                          font=("Microsoft YaHei", 9), anchor="w")
    status_lbl.grid(row=3, column=0, sticky="ew", padx=18, pady=(6, 2))

    btns = tk.Frame(root, bg=BG)
    btns.grid(row=4, column=0, sticky="ew", padx=14, pady=(2, 4))

    def engine_cmd(extra=()):
        if getattr(sys, "frozen", False):
            base = [sys.executable]
        else:
            base = [sys.executable, os.path.join(app_dir(), "blink.py")]
        return base + list(extra)

    def write_cfg():
        data = {k: v.get() for k, v in sliders.items()}
        data["monitors"] = mon_spec()
        data["opacity"] = int(round(data["opacity"]))
        try:
            save_config(data)
            if child["p"] and child["p"].poll() is None:
                status("▶ 运行中 · 参数已热更新 ✓", GRN)
            else:
                status("⚙ 配置已保存 (注册表)")
        except OSError as e:
            status(f"⚠ 写配置失败: {e}", "#f87171")

    def on_change():
        if write_job[0]:
            root.after_cancel(write_job[0])
        write_job[0] = root.after(300, write_cfg)

    def on_mon_change():
        running = child["p"] is not None and child["p"].poll() is None
        if running and mon_spec() == child["mons"]:
            return
        write_cfg()                    # 先存注册表 — 子进程读注册表, 不读控件
        if running:
            start()                    # 重启引擎应用新屏幕集合

    def stop():
        p = child["p"]
        child["p"] = None
        if p and p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=3)
            except subprocess.TimeoutExpired:
                p.kill()
            status("⏹ 已停止")

    def start(demo=False):
        stop()
        p = subprocess.Popen(engine_cmd(["--demo"] if demo else []),
                             creationflags=subprocess.CREATE_NO_WINDOW)
        child["p"] = p
        child["mons"] = mon_spec()
        status(f"▶ 运行中 · PID {p.pid}" + (" · 演示×3" if demo else ""), GRN)

    def poll_child():
        p = child["p"]
        if p is not None and p.poll() is None:
            pass
        elif p is not None:
            child["p"] = None
            status("⏹ 引擎已退出 (F10)")
        root.after(600, poll_child)

    def mk_btn(text, cmd, primary=False):
        bgc = ACC if primary else "#2e2e38"
        fgc = "#16161c" if primary else FG
        b = tk.Button(btns, text=text, command=cmd, bd=0, relief="flat",
                      bg=bgc, fg=fgc, activebackground=bgc, activeforeground=fgc,
                      font=("Microsoft YaHei", 10, "bold" if primary else ""),
                      padx=20, pady=7, cursor="hand2",
                      highlightthickness=1, highlightbackground=LINE)
        hov = "#93a1ff" if primary else "#3a3a46"
        b.bind("<Enter>", lambda e, bb=b, c=hov: bb.config(bg=c))
        b.bind("<Leave>", lambda e, bb=b, c=bgc: bb.config(bg=c))
        return b

    mk_btn("▶ 启动", start, primary=True).pack(side="left")
    mk_btn("⏹ 停止", stop).pack(side="left", padx=8)
    mk_btn("⚡ 演示×3", lambda: start(demo=True)).pack(side="left")

    tk.Label(root, text="v1.1 · 滑杆热更新 · F9 暂停 / F10 退出", bg=BG, fg=MUT,
             font=("Microsoft YaHei", 8), anchor="w").grid(
        row=5, column=0, sticky="ew", padx=18, pady=(0, 10))

    write_cfg()
    root.after(600, poll_child)
    root.update_idletasks()
    w = root.winfo_reqwidth()
    root.geometry(f"+{max(0, root.winfo_screenwidth() - w - 24)}+36")
    root.mainloop()
    return 0


# ───────────────────────── CLI ─────────────────────────
def parse_args():
    ap = argparse.ArgumentParser(
        description="多屏幕眨眼黑幕: 上下黑幕合拢遮盖再打开",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例:\n"
               "  眨眼.exe                (双击: 控制面板)\n"
               "  眨眼.exe --list\n"
               "  眨眼.exe -m 0,2 --hold 0.8 --gap 4 --jitter 0.3\n"
               "  眨眼.exe --demo\n"
               "  pythonw blink.py        (静默; F10 退出)\n")
    ap.add_argument("-m", "--monitors", default=None,
                    help="生效屏幕: all / primary / 0,2 / DISPLAY2 (默认 all)")
    ap.add_argument("--list", action="store_true", help="列出屏幕后退出")
    ap.add_argument("--hold", type=float, default=None,
                    help="完全遮盖时长, 秒 (默认 0.6)")
    ap.add_argument("--gap", type=float, default=None,
                    help="两次眨眼间隙, 秒 (默认 5.0)")
    ap.add_argument("--close-t", type=float, default=None,
                    help="合拢滑动时长, 秒 (默认 0.13)")
    ap.add_argument("--open-t", type=float, default=None,
                    help="张开滑动时长, 秒 (默认 0.20)")
    ap.add_argument("--opacity", type=int, default=None,
                    help="黑幕不透明度 1-255 (默认 255)")
    ap.add_argument("--jitter", type=float, default=None,
                    help="间隙随机抖动 0-1, 如 0.3=±30%% (默认 0)")
    ap.add_argument("--demo", action="store_true",
                    help="演示模式: 眨 3 次自动退出")
    ap.add_argument("--no-hotkey", action="store_true",
                    help="禁用 F9/F10 全局热键")
    ap.add_argument("--config", default=None,
                    help="JSON 配置路径 (默认 exe 旁 blink_config.json)")
    ap.add_argument("--ui", action="store_true",
                    help="打开 tkinter 控制面板")
    return ap.parse_args()


def main():
    args = parse_args()
    frozen = getattr(sys, "frozen", False)
    explicit = any(v is not None for v in (
        args.monitors, args.hold, args.gap, args.close_t, args.open_t,
        args.opacity, args.jitter, args.config)) or args.list or args.demo
    if args.ui or (frozen and not explicit):
        return run_ui()

    enum_monitors()
    if not _monitors:
        sys.exit("没找到任何屏幕")

    if args.list:
        for i, (l, t, r, b, dev, prim) in enumerate(_monitors):
            star = "  ★主屏" if prim else ""
            log(f"[{i}] {(dev or f'MON#{i}'):16} {r - l}x{b - t}  位置({l},{t}){star}")
        return 0

    cfg = dict(DEFAULT_CFG)
    cpath = args.config or config_path()
    if os.path.isfile(cpath):
        cfg.update(load_config(cpath))
        try:
            _cfg_mtime[0] = os.path.getmtime(cpath)
        except OSError:
            pass
    for k in ("hold", "gap", "close_t", "open_t", "opacity", "jitter", "monitors"):
        v = getattr(args, k)
        if v is not None:
            cfg[k] = v
    for k in ("hold", "gap", "close_t", "open_t", "jitter"):
        cfg[k] = max(0.0, float(cfg[k]))
    cfg["opacity"] = max(1, min(255, int(cfg["opacity"])))

    _mspec = str(cfg["monitors"]).strip()
    sel = select_monitors(_mspec)
    if not sel and _mspec.lower() not in ("", "none", "off"):
        sys.exit(f"没有匹配的屏幕: {cfg['monitors']}")

    if args.demo:
        cfg["gap"] = 1.0
        cfg["hold"] = min(cfg["hold"], 0.5)

    cls = register_class()
    create_bars(cls, sel, cfg["opacity"])

    # 隐藏消息窗: 接 WM_HOTKEY
    _msg_hwnd = user32.CreateWindowExW(0, cls, "blinkmsg", 0,
                                       0, 0, 0, 0, None, None, _hinst, None)
    if _msg_hwnd and not args.no_hotkey:
        user32.RegisterHotKey(_msg_hwnd, HK_PAUSE, MOD_NOREPEAT, VK_F9)
        user32.RegisterHotKey(_msg_hwnd, HK_QUIT, MOD_NOREPEAT, VK_F10)

    log("眨眼 · 多屏幕黑幕")
    for i, m in enumerate(_monitors):
        mark = "→" if i in sel else " "
        star = " ★" if m[5] else ""
        log(f" {mark} [{i}] {m[4]} {m[2] - m[0]}x{m[3] - m[1]}{star}")
    if not sel:
        log("（无生效屏幕 · 引擎待命, F10 退出）")
    log(f"遮盖 {cfg['hold']:.2f}s · 间隙 {cfg['gap']:.2f}s · 滑动 {cfg['close_t']}/{cfg['open_t']}s"
        f" · 不透明度 {cfg['opacity']}"
        + (f" · 抖动 ±{cfg['jitter']:.0%}" if cfg["jitter"] else ""))
    if os.path.isfile(cpath):
        log(f"配置 {cpath} (UI 热更新)")
    if not args.no_hotkey:
        log("F9 暂停/恢复 · F10 退出" + (" · demo: 眨3次退出" if args.demo else ""))

    try:
        main_loop(cfg, cpath, args.demo)
    except KeyboardInterrupt:
        pass
    cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())