"""窗口检测：找出「当前正在看的视频」。

策略（按优先级）：
  1. 前台窗口如果是浏览器 → 直读地址栏 URL，拿到 BV 号；
  2. 前台不是浏览器（例如 WorkBuddy 抢了焦点）→ 枚举所有浏览器窗口，
     逐个读地址栏，挑出正在播放视频的那个；
  3. 地址栏读不到 → 退回窗口标题解析 / 标题搜索。

不截屏、不录屏，只读窗口元信息与地址栏文本。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt

from .common import log

BROWSERS = {
    "chrome.exe": "Chrome", "msedge.exe": "Edge", "firefox.exe": "Firefox",
    "brave.exe": "Brave", "360se.exe": "360", "360chrome.exe": "360",
    "qqbrowser.exe": "QQ浏览器", "sogouexplorer.exe": "搜狗", "opera.exe": "Opera",
}

_u = ctypes.windll.user32
_k = ctypes.windll.kernel32


def _proc_name(pid: int) -> str:
    try:
        h = _k.OpenProcess(0x1000, False, pid)
        if not h:
            return ""
        buf = ctypes.create_unicode_buffer(1024)
        size = wt.DWORD(1024)
        _k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        _k.CloseHandle(h)
        return buf.value.rsplit("\\", 1)[-1].lower()
    except Exception:
        return ""


def foreground() -> dict:
    hwnd = _u.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    _u.GetWindowTextW(hwnd, buf, 512)
    pid = wt.DWORD(0)
    _u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return {"hwnd": hwnd, "title": buf.value, "pid": pid.value,
            "exe": _proc_name(pid.value)}


def list_windows() -> list[dict]:
    """枚举可见的顶层窗口。"""
    out = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        if not _u.IsWindowVisible(hwnd):
            return True
        n = _u.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 2)
        _u.GetWindowTextW(hwnd, buf, n + 2)
        pid = wt.DWORD(0)
        _u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        exe = _proc_name(pid.value)
        if exe in BROWSERS:
            out.append({"hwnd": hwnd, "title": buf.value, "pid": pid.value, "exe": exe})
        return True

    _u.EnumWindows(cb, 0)
    return out


_ADDR_NAMES = ("地址和搜索栏", "地址栏", "Address and search bar", "Search or enter address")


def read_address_bar(hwnd: int) -> str | None:
    """用 UI Automation 读取浏览器地址栏文本。

    Chromium 系（Chrome/Edge）的地址栏是 ClassName=OmniboxViewViews 的 Edit 控件，
    用 uiautomation 的按类型深度搜索最快（约 0.0s），比逐层遍历整棵 UIA 树稳得多。
    """
    try:
        import uiautomation as auto
        auto.SetGlobalSearchTimeout(2.5)
        win = auto.ControlFromHandle(hwnd)
        if not win:
            return None

        candidates = []
        try:
            ed = win.EditControl(searchDepth=14)
            if ed:
                candidates.append(ed)
        except Exception:
            pass

        for ctl in candidates:
            try:
                val = ctl.GetValuePattern().Value
            except Exception:
                continue
            val = (val or "").strip()
            if val and ("." in val or ":" in val):
                return val
    except Exception as e:  # noqa: BLE001
        log(f"地址栏读取失败：{type(e).__name__}: {e}")
    return None


def candidates() -> list[dict]:
    """返回候选窗口列表：前台优先，其后是所有浏览器窗口。"""
    out, seen = [], set()
    fg = foreground()
    if fg["exe"] in BROWSERS or fg["title"]:
        out.append(fg)
        seen.add(fg["hwnd"])
    for w in list_windows():
        if w["hwnd"] not in seen:
            out.append(w)
            seen.add(w["hwnd"])
    return out
