"""用系统浏览器内核开一个「应用窗口」（无地址栏、无标签页），
像本地软件一样双击就有界面。

做法：Edge / Chrome 的 --app 模式 + Win32 窗口校正。
  - 不加 --user-data-dir：复用已安装内核，不额外占磁盘（不会新建 profile 目录）
  - Edge 已在运行时 --window-size 常被忽略，所以窗口出现后再用 SetWindowPos 摆正
  - 已存在「课程助手」窗口时不再开新的，直接把那个窗口提到前台
找不到可用浏览器时退回默认浏览器的普通标签页。
"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
import webbrowser
from ctypes import wintypes
from pathlib import Path

TITLE_KEY = "课程助手"
# Chromium 内核浏览器的常见安装位置
_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files\360Chrome\Chrome\Application\360chrome.exe",
]

_u = ctypes.windll.user32
_CB = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def find_browser() -> str | None:
    for p in _CANDIDATES:
        if p and Path(p).is_file():
            return p
    return None


def _app_windows() -> list[int]:
    """返回标题含「课程助手」的 Chromium 窗口句柄。"""
    found: list[int] = []

    def cb(hwnd, _):
        try:
            n = _u.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                _u.GetWindowTextW(hwnd, buf, n + 1)
                cls = ctypes.create_unicode_buffer(64)
                _u.GetClassNameW(hwnd, cls, 64)
                if TITLE_KEY in buf.value and "Chrome_WidgetWin" in cls.value:
                    found.append(hwnd)
        except Exception:
            pass
        return True

    _u.EnumWindows(_CB(cb), 0)
    return found


def focus_existing() -> bool:
    """已有窗口就提到前台，避免重复开窗。"""
    hs = _app_windows()
    if not hs:
        return False
    h = hs[0]
    if _u.IsIconic(h):
        _u.ShowWindow(h, 9)  # SW_RESTORE
    _u.SetForegroundWindow(h)
    return True


def _place(hwnd: int, size: tuple[int, int]) -> None:
    """把窗口摆到屏幕中央并设为指定大小。"""
    work = wintypes.RECT()
    _u.SystemParametersInfoW(0x0030, 0, ctypes.byref(work), 0)  # SPI_GETWORKAREA
    sw, sh = work.right - work.left, work.bottom - work.top
    w = min(size[0], sw - 40)
    h = min(size[1], sh - 40)
    x = work.left + (sw - w) // 2
    y = work.top + (sh - h) // 2
    # SWP_NOZORDER(4) | SWP_NOACTIVATE(16) 之外的常规调整
    _u.SetWindowPos(hwnd, 0, x, y, w, h, 0x0004)


def open_app_window(url: str, size: tuple[int, int] = (1200, 900)) -> bool:
    """开应用窗口（或复用已有窗口）。成功返回 True。"""
    if focus_existing():
        return True

    exe = find_browser()
    if not exe:
        webbrowser.open(url)
        return False

    before = set(_app_windows())
    args = [
        exe,
        f"--app={url}",
        f"--window-size={size[0]},{size[1]}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-features=Translate",
    ]
    try:
        subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
            close_fds=True,
            creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
            | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
    except Exception:  # noqa: BLE001
        webbrowser.open(url)
        return False

    # 窗口是异步创建的，等它出现再校正尺寸（最多等 6 秒）
    for _ in range(24):
        time.sleep(0.25)
        for h in _app_windows():
            if h not in before:
                try:
                    _place(h, size)
                except Exception:
                    pass
                return True
    return True


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/"
    ok = open_app_window(url)
    print("app window" if ok else "fallback to browser tab", url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
