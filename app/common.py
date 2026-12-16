"""通用工具层：路径、JSON 读写、HTTP、日志。

设计原则：只用标准库，避免额外依赖；所有路径基于工作区根目录推导。
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA = ROOT / "data"
DATA_RAW = DATA / "raw"
DATA_PENDING = DATA / "pending"
DATA_SUMMARY = DATA / "summary"
DATA_KNOWLEDGE = DATA / "knowledge"
KNOWLEDGE = ROOT / "knowledge"
OUTPUT = ROOT / "output" / "笔记"
STATE_PATH = DATA / "state.json"
LOG_PATH = DATA / "patrol.log"

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
)

for _d in (DATA, DATA_RAW, DATA_PENDING, DATA_SUMMARY, DATA_KNOWLEDGE, KNOWLEDGE, OUTPUT):
    _d.mkdir(parents=True, exist_ok=True)


def now_str(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    return datetime.now().strftime(fmt)


def today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def log(msg: str) -> None:
    line = f"[{now_str()}] {msg}"
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_json(path: Path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {} if default is None else default


def save_json(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def http_get(url: str, *, referer: str = "https://www.bilibili.com/",
             timeout: int = 20, retries: int = 2, binary: bool = False):
    """带 UA/Referer 的 GET，失败重试，最终失败返回 None。"""
    headers = {
        "User-Agent": UA,
        "Referer": referer,
        "Accept": "*/*",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Connection": "close",
    }
    last = None
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
            return raw if binary else raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}"
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
        if i < retries:
            time.sleep(1.2 * (i + 1))
    log(f"http_get 失败 {url} -> {last}")
    return None


def http_json(url: str, **kw):
    txt = http_get(url, **kw)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


_BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_filename(name: str, limit: int = 60) -> str:
    name = _BAD.sub("_", (name or "").strip())
    name = re.sub(r"\s+", " ", name).strip(" ._")
    return (name[:limit] or "未命名").strip()


def content_key(content_id: str) -> str:
    """内容 ID → 文件名/状态键。合集分P会把 BV1xx#p12 变成 BV1xx_p12。"""
    return (content_id or "").replace("#", "_").replace("/", "_").strip()


def fmt_duration(sec) -> str:
    try:
        sec = int(sec)
    except Exception:
        return "未知"
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def ts_to_sec(ts: str) -> int:
    parts = [p for p in re.split(r"[:：]", str(ts)) if p.strip().isdigit()]
    total = 0
    for p in parts:
        total = total * 60 + int(p)
    return total


def sec_to_ts(sec: int) -> str:
    sec = max(0, int(sec))
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def stdout_json(obj) -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(json.dumps(obj, ensure_ascii=False, indent=2))
