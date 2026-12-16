"""桌面启动入口：无控制台窗口启动课程助手，并打开一个独立的「应用窗口」。

行为：
  - 本地服务已在运行 → 直接把应用窗口指到那个端口（不会启动第二个调度线程）；
  - 否则启动服务，服务起来后自己弹出应用窗口。
关闭应用窗口不会停止巡检（服务仍在后台跑）；想彻底退出用页面底部的「退出应用」。
启动异常会写进 data/startup.log，方便排查。
"""
from __future__ import annotations

import os
import sys
import traceback
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def find_running() -> int | None:
    """先用 socket 快速探端口（毫秒级），命中再确认是不是本服务。"""
    import socket

    for port in range(8765, 8791):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(0.15)
        try:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                continue
        finally:
            s.close()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=1.5) as r:
                if r.status == 200:
                    return port
        except Exception:
            continue
    return None


def log(msg: str) -> None:
    try:
        p = ROOT / "data" / "startup.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {msg}\n")
    except Exception:
        pass


def main() -> None:
    from app.window import open_app_window

    log(f"启动请求 pid={os.getpid()}")
    port = find_running()
    if port:
        log(f"服务已在 {port}，只打开窗口")
        open_app_window(f"http://127.0.0.1:{port}/")
        return
    from app import server

    log("启动本地服务")
    server.main()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:  # noqa: BLE001
        log("启动失败：\n" + traceback.format_exc())
        raise

