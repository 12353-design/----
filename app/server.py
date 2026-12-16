"""课程助手 · 本地 Web 服务（纯标准库，无需 WorkBuddy 运行）。

启动：python app/server.py   （或双击桌面快捷方式 → pythonw 静默启动）
职责：
  - 提供前端页面（app/web/index.html）
  - 内置调度线程，按设定的间隔巡检浏览器当前视频
  - 发现新视频 → 本地规则引擎生成 summary → 更新知识地图 → 渲染 Word
  - 通过 HTTP 暴露状态、事件流、待处理队列与笔记列表
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from app import detect, mapstore  # noqa: E402
from app.common import (DATA, DATA_KNOWLEDGE, KNOWLEDGE, OUTPUT, STATE_PATH,  # noqa: E402
                        content_key, load_json, log, now_str, save_json)
from app.finalize import finalize as run_finalize  # noqa: E402
from app.summarize_local import build_summary  # noqa: E402

UI_STATE = DATA / "ui_state.json"
WEB = Path(__file__).resolve().parent / "web"
DEFAULTS = {"running": False, "interval": 300, "auto_summary": True}
MIN_INTERVAL = 15


class State:
    def __init__(self) -> None:
        self.cfg = {**DEFAULTS, **load_json(UI_STATE, {})}
        # RLock：配置接口在持锁状态下还会调 emit()，普通 Lock 会自锁死
        self.lock = threading.RLock()
        self.events: deque[dict] = deque(maxlen=400)
        self.next_run = 0.0
        self.last_poll = ""
        self.last_window = {"title": "", "exe": ""}
        self.busy = False
        self.seq = 0
        self._load_history()

    # ---------- 事件 ----------
    def emit(self, level: str, msg: str, ts: str | None = None, **extra) -> None:
        with self.lock:
            self.seq += 1
            ev = {"id": self.seq, "ts": ts or now_str("%H:%M:%S"), "level": level, "msg": msg}
            ev.update(extra)
            self.events.appendleft(ev)
        log(f"[ui:{level}] {msg}")

    def _load_history(self) -> None:
        st = load_json(STATE_PATH, {})
        rows = [(k, r) for k, r in st.get("videos", {}).items() if r.get("status") == "done"]
        rows.sort(key=lambda kv: kv[1].get("summarized_at", ""))
        for key, rec in rows[-12:]:
            when = (rec.get("summarized_at") or "")[11:19]
            self.emit("note", f"已生成笔记：{rec.get('title','')[:26]}",
                      ts=when or None, key=key, docx=rec.get("docx", ""))

    def save(self) -> None:
        save_json(UI_STATE, self.cfg)


S = State()


def _persist_cfg() -> None:
    S.save()


# ---------------- 业务动作 ----------------
def summarize_and_finalize(key: str) -> dict:
    raw_path = DATA / "raw" / f"{key}.json"
    if not raw_path.exists():
        S.emit("error", f"缺少原始数据：{key}")
        return {"status": "error", "error": "no_raw"}
    raw = load_json(raw_path, {})
    subject = (raw.get("_subject") or {}).get("name") or "未分类"
    is_new = not mapstore.exists(subject)
    S.emit("info", f"开始本地总结：{raw.get('title','')[:24]}（学科：{subject}）", key=key)
    summary = build_summary(raw, subject, is_new)
    save_json(DATA / "summary" / f"{key}.json", summary)
    res = run_finalize(key)
    if res.get("status") == "done":
        S.emit("note", f"笔记已生成：{Path(res['docx']).name[:34]}",
               key=key, docx=res.get("docx", ""), subject=res.get("subject"))
    else:
        S.emit("error", f"生成失败：{res.get('error') or res.get('problems')}", key=key)
    return res


def _python_exe() -> str:
    """用 python.exe 而不是 pythonw.exe，保证子进程的 stdout 可用。"""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe":
        alt = exe.with_name("python.exe")
        if alt.exists():
            return str(alt)
    return str(exe)


def do_poll(auto: bool = True) -> dict:
    with S.lock:
        if S.busy:
            return {"status": "busy"}
        S.busy = True
    try:
        fg = detect.foreground()
        S.last_window = {"title": fg.get("title", "")[:80], "exe": fg.get("exe", "")}
        S.last_poll = now_str("%H:%M:%S")

        # 巡检放进子进程：UI Automation 偶发长时间阻塞，隔离后可用超时强杀，
        # 保证 Web 服务与调度线程永远不被拖死。
        try:
            proc = subprocess.run(
                [_python_exe(), str(ROOT / "app" / "patrol.py")],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=75, cwd=str(ROOT),
            )
            out = (proc.stdout or "").strip()
            res = json.loads(out) if out.startswith("{") else {
                "status": "error", "error": (proc.stderr or "巡检无输出")[-200:]}
        except subprocess.TimeoutExpired:
            S.emit("error", "巡检超时（75 秒），已终止本轮；可能是浏览器窗口未响应")
            return {"status": "timeout"}

        status = res.get("status")

        if status == "new":
            S.emit("new", f"发现新视频：{res.get('title','')[:30]}",
                   key=res.get("key"), subject=res.get("subject"))
            if auto and S.cfg.get("auto_summary"):
                summarize_and_finalize(res["key"])
        elif status == "silent":
            reason = res.get("reason")
            if reason == "no_video_window":
                S.emit("silent", "本轮巡检：当前窗口不是视频页，静默跳过")
            elif reason == "already_done":
                S.emit("silent", f"本轮巡检：{res.get('title','')[:22]} 已收录过，静默")
            else:
                S.emit("silent", f"本轮巡检：{reason}，静默")
        else:
            S.emit("error", f"巡检异常：{res.get('error') or res.get('reason') or status}")
        return res
    except Exception as e:  # noqa: BLE001
        S.emit("error", f"巡检异常：{type(e).__name__}: {e}")
        log(traceback.format_exc())
        return {"status": "error", "error": str(e)}
    finally:
        with S.lock:
            S.busy = False


def scheduler() -> None:
    while True:
        time.sleep(1)
        if not S.cfg.get("running"):
            continue
        if time.time() < S.next_run:
            continue
        interval = max(MIN_INTERVAL, int(S.cfg.get("interval", 300)))
        S.next_run = time.time() + interval
        threading.Thread(target=do_poll, kwargs={"auto": True}, daemon=True).start()


# ---------------- 状态汇总 ----------------
def notes_list() -> list[dict]:
    st = load_json(STATE_PATH, {})
    out = []
    for key, rec in st.get("videos", {}).items():
        if rec.get("status") != "done":
            continue
        p = Path(rec.get("docx", ""))
        exists = p.exists()
        out.append({
            "key": key,
            "title": rec.get("title", ""),
            "subject": rec.get("subject", ""),
            "points": rec.get("points", 0),
            "when": rec.get("summarized_at", ""),
            "docx": str(p) if exists else "",
            "missing": not exists,
            "size_kb": round(p.stat().st_size / 1024) if exists else 0,
        })
    out.sort(key=lambda x: x["when"], reverse=True)
    return out


def pending_list() -> list[dict]:
    st = load_json(STATE_PATH, {})
    out = []
    for key, rec in st.get("videos", {}).items():
        if rec.get("status") in ("done", "skipped"):
            continue
        out.append({"key": key, "title": rec.get("title", ""),
                    "subject": rec.get("subject", "")})
    # 有 raw 但没 summary 的，也算待处理
    for f in sorted((DATA / "raw").glob("*.json")):
        key = f.stem
        if (DATA / "summary" / f"{key}.json").exists():
            continue
        if any(o["key"] == key for o in out):
            continue
        raw = load_json(f, {})
        out.append({"key": key, "title": raw.get("title", ""),
                    "subject": (raw.get("_subject") or {}).get("name", "")})
    return out


def subjects_list() -> list[dict]:
    out = []
    for f in sorted(DATA_KNOWLEDGE.glob("*.json")):
        idx = load_json(f, {})
        if not idx:
            continue
        videos = idx.get("videos") or []
        out.append({
            "name": idx.get("subject", f.stem),
            "videos": len(videos),
            "points": sum(len(v.get("points") or []) for v in videos),
            "updated": idx.get("updated", ""),
            "map": str(KNOWLEDGE / idx.get("subject", f.stem) / "知识地图.md"),
        })
    out.sort(key=lambda x: -x["points"])
    return out


def build_state() -> dict:
    st = load_json(STATE_PATH, {})
    subs = subjects_list()
    notes = notes_list()
    pending = pending_list()
    running = bool(S.cfg.get("running"))
    next_in = int(max(0, S.next_run - time.time())) if running else 0
    return {
        "running": running,
        "interval": int(S.cfg.get("interval", 300)),
        "auto_summary": bool(S.cfg.get("auto_summary")),
        "busy": S.busy,
        "next_in": next_in,
        "last_poll": S.last_poll,
        "last_patrol": st.get("last_patrol", ""),
        "window": S.last_window,
        "counters": {
            "videos": len([v for v in st.get("videos", {}).values()
                           if v.get("status") == "done"]),
            "notes": len(notes),
            "subjects": len(subs),
            "points": sum(s["points"] for s in subs),
        },
        "pending": pending,
        "notes": notes,
        "subjects": subs,
        "events": list(S.events)[:120],
        "server_time": now_str("%H:%M:%S"),
    }


def brief_text(key: str) -> str:
    p = DATA / "pending" / f"{key}.md"
    if p.exists():
        return p.read_text(encoding="utf-8", errors="replace")[:12000]
    done = DATA / "pending" / "done" / f"{key}.md"
    if done.exists():
        return done.read_text(encoding="utf-8", errors="replace")[:12000]
    return "（简报不存在，可能已被处理）"


def map_detail(subject: str) -> dict:
    idx = load_json(DATA_KNOWLEDGE / f"{subject}.json", {})
    return {
        "subject": subject,
        "videos": [{"title": v.get("title"), "up": v.get("up"),
                    "duration": v.get("duration"), "added": v.get("added"),
                    "url": v.get("watch_url"),
                    "points": [{"name": p.get("name"), "ts": p.get("timestamp"),
                                "branch": p.get("branch")}
                               for p in (v.get("points") or [])]}
                   for v in (idx.get("videos") or [])],
    }


# ---------------- HTTP ----------------
class Handler(BaseHTTPRequestHandler):
    server_version = "CourseHelper/1.1"

    def log_message(self, fmt, *args):  # 静音默认访问日志
        pass

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _body(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if not n:
                return {}
            return json.loads(self.rfile.read(n).decode("utf-8") or "{}")
        except Exception:
            return {}

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            f = WEB / "index.html"
            if not f.exists():
                return self._send(500, b"index.html missing", "text/plain; charset=utf-8")
            return self._send(200, f.read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/state":
            return self._json(build_state())
        if u.path == "/api/brief":
            return self._json({"key": q.get("key", [""])[0],
                               "text": brief_text(q.get("key", [""])[0])})
        if u.path == "/api/map":
            return self._json(map_detail(q.get("subject", [""])[0]))
        if u.path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        return self._json({"error": "not found"}, 404)

    def do_POST(self):  # noqa: N802
        u = urlparse(self.path)
        body = self._body()

        if u.path == "/api/config":
            with S.lock:
                if "running" in body:
                    S.cfg["running"] = bool(body["running"])
                    if S.cfg["running"]:
                        S.next_run = time.time() + 1
                        S.emit("info", f"已启动巡检，间隔 {S.cfg['interval']} 秒")
                    else:
                        S.emit("info", "已停止巡检")
                if "interval" in body:
                    try:
                        S.cfg["interval"] = max(MIN_INTERVAL, int(body["interval"]))
                    except Exception:
                        pass
                    if S.cfg.get("running"):
                        S.next_run = time.time() + S.cfg["interval"]
                    S.emit("info", f"巡检间隔调整为 {S.cfg['interval']} 秒")
                if "auto_summary" in body:
                    S.cfg["auto_summary"] = bool(body["auto_summary"])
                    S.emit("info", "自动总结：" + ("开" if S.cfg["auto_summary"] else "关"))
            _persist_cfg()
            return self._json(build_state())

        if u.path == "/api/poll":
            threading.Thread(target=do_poll, kwargs={"auto": True}, daemon=True).start()
            return self._json({"ok": True, "msg": "已在后台开始巡检"})

        if u.path == "/api/summarize":
            key = (body.get("key") or "").strip()
            if not key:
                return self._json({"error": "缺少 key"}, 400)
            threading.Thread(target=summarize_and_finalize, args=(key,),
                             daemon=True).start()
            return self._json({"ok": True})

        if u.path == "/api/render":
            # 用已存在的 summary JSON 重新渲染 Word（不重新总结，保住原有质量）
            key = (body.get("key") or "").strip()
            if not key:
                return self._json({"error": "缺少 key"}, 400)
            if not (DATA / "summary" / f"{key}.json").exists():
                return self._json({"error": "没有可复用的总结，请改用「生成笔记」"}, 400)

            def _go(k: str):
                res = run_finalize(k)
                if res.get("status") == "done":
                    S.emit("note", f"已按原总结重新渲染：{Path(res['docx']).name[:30]}",
                           key=k, docx=res.get("docx", ""))
                else:
                    S.emit("error", f"重新渲染失败：{res.get('error')}")

            threading.Thread(target=_go, args=(key,), daemon=True).start()
            return self._json({"ok": True})

        if u.path == "/api/open":
            p = Path((body.get("path") or "").strip())
            try:
                p.resolve().relative_to(ROOT.resolve())
            except Exception:
                return self._json({"error": "只能打开工作区内的文件"}, 403)
            if not p.exists():
                return self._json({"error": "文件不存在"}, 404)
            try:
                os.startfile(str(p))  # noqa: S606
                return self._json({"ok": True})
            except Exception as e:  # noqa: BLE001
                return self._json({"error": str(e)}, 500)

        if u.path == "/api/reveal":
            # 打开笔记所在目录（资源管理器）
            target = Path((body.get("path") or str(OUTPUT)).strip())
            try:
                target.resolve().relative_to(ROOT.resolve())
            except Exception:
                return self._json({"error": "只能打开工作区内的目录"}, 403)
            if not target.exists():
                return self._json({"error": "目录不存在"}, 404)
            try:
                if target.is_dir():
                    os.startfile(str(target))  # noqa: S606
                else:
                    os.startfile(str(target.parent))  # noqa: S606
                return self._json({"ok": True})
            except Exception as e:  # noqa: BLE001
                return self._json({"error": str(e)}, 500)

        if u.path == "/api/quit":
            S.emit("info", "收到退出指令，服务即将关闭")
            self._json({"ok": True})

            def _die() -> None:
                time.sleep(0.6)
                os._exit(0)

            threading.Thread(target=_die, daemon=True).start()
            return

        return self._json({"error": "not found"}, 404)


def pick_port(start: int = 8765, end: int = 8790) -> int:
    for port in range(start, end):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("没有可用端口")


def main() -> int:
    port = pick_port()
    threading.Thread(target=scheduler, daemon=True).start()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    S.emit("info", f"服务已启动：{url}")
    print(f"课程助手已启动: {url}")
    if "--no-browser" not in sys.argv:
        from app.window import open_app_window

        threading.Timer(0.8, lambda: open_app_window(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
