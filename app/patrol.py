"""巡检入口：检测当前播放的视频，判断是新是旧，新则采集并生成简报。

用法：
  python app/patrol.py                  # 正常巡检（供定时任务调用）
  python app/patrol.py --force          # 忽略去重，强制重新处理当前视频
  python app/patrol.py --bvid BV1xx     # 指定视频（联调 / 手动补录）
  python app/patrol.py --url <链接>      # 指定链接
  python app/patrol.py --list           # 查看已收录的视频
  python app/patrol.py --schema         # 打印 summary JSON 契约
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import adapters, classify, collect, detect, mapstore  # noqa: E402
from app.common import (DATA_PENDING, DATA_RAW, STATE_PATH, content_key,  # noqa: E402
                        load_json, log, now_str, save_json, stdout_json)
from app.schema import SCHEMA, validate  # noqa: E402

MIN_SECONDS = 60  # 太短的视频（短视频/切片）不当作课程


def _state() -> dict:
    st = load_json(STATE_PATH, {})
    st.setdefault("videos", {})
    return st


def find_current() -> dict | None:
    """在候选窗口里找出正在播放的视频。"""
    best = None
    for w in detect.candidates():
        url = ""
        if w["exe"] in detect.BROWSERS:
            url = detect.read_address_bar(w["hwnd"]) or ""
        ad = adapters.pick(url, w["title"], w["exe"])
        if not ad:
            continue
        cid = ad.parse_id(url, w["title"])
        if cid:
            return {"adapter": ad, "content_id": cid, "url": url,
                    "window": w, "partial": False}
        if best is None:
            best = {"adapter": ad, "content_id": None, "url": url,
                    "window": w, "partial": True}
    return best


def patrol(force: bool = False, bvid: str | None = None, url: str | None = None) -> dict:
    st = _state()

    if bvid:
        ad, cid, cur = adapters.by_name("bilibili"), bvid, None
    elif url:
        ad = adapters.pick(url, "", "")
        cid = ad.parse_id(url, "") if ad else None
        cur = None
    else:
        cur = find_current()
        if not cur:
            log("巡检：未发现正在播放的视频")
            return {"status": "silent", "reason": "no_video_window"}
        ad, cid = cur["adapter"], cur["content_id"]

    if not ad or not cid:
        log("巡检：窗口命中但未能解析内容 ID")
        return {"status": "silent", "reason": "id_not_resolved",
                "adapter": getattr(ad, "name", None)}

    # 去重：同一条内容（含分P）只处理一次（--force 除外）
    key = content_key(cid)
    if not force and key in st["videos"]:
        rec = st["videos"][key]
        log(f"巡检：{key} 已处理过（{str(rec.get('title',''))[:20]}），保持静默")
        return {"status": "silent", "reason": "already_done",
                "content_id": cid, "title": rec.get("title", "")}

    log(f"巡检：发现新视频 {key}")
    try:
        raw = collect.collect(ad, cid)
    except NotImplementedError as e:
        return {"status": "unsupported", "reason": str(e), "content_id": cid}
    except Exception as e:  # noqa: BLE001
        log(f"采集失败 {key}: {type(e).__name__}: {e}")
        return {"status": "error", "stage": "collect", "content_id": cid,
                "error": f"{type(e).__name__}: {e}"}

    duration = raw.get("duration") or 0
    if duration and duration < MIN_SECONDS:
        log(f"跳过短视频 {key}（{duration}s）")
        st["videos"][key] = {"title": raw.get("title"), "skipped": True,
                             "reason": "too_short", "seen": now_str()}
        st["last_patrol"] = now_str()
        save_json(STATE_PATH, st)
        return {"status": "silent", "reason": "too_short", "content_id": cid}

    subject = raw.get("_subject") or {}
    name = subject.get("name") or "未分类"
    is_new_subject = not mapstore.exists(name)

    st["videos"][key] = {
        "content_id": cid,
        "bvid": raw.get("bvid"),
        "title": raw.get("title"),
        "up": raw.get("up"),
        "subject": name,
        "first_seen": now_str(),
        "status": "pending_summary",
        "raw": f"data/raw/{key}.json",
        "brief": f"data/pending/{key}.md",
    }
    st["last_patrol"] = now_str()
    save_json(STATE_PATH, st)

    return {
        "status": "new",
        "content_id": cid,
        "key": key,
        "title": raw.get("title"),
        "up": raw.get("up"),
        "duration": raw.get("duration_str"),
        "subject": name,
        "subject_confidence": subject.get("confidence"),
        "is_new_subject": is_new_subject,
        "data_stats": {
            "subtitle_lines": len((raw.get("subtitle") or {}).get("lines") or []),
            "danmaku": (raw.get("danmaku") or {}).get("total", 0),
            "comments": (raw.get("comments") or {}).get("total", 0),
            "outline_pages": raw.get("pages_count", 0),
        },
        "raw_path": str(DATA_RAW / f"{key}.json"),
        "brief_path": str(DATA_PENDING / f"{key}.md"),
        "next": [
            f"阅读 {DATA_PENDING / (key + '.md')}",
            f"按 --schema 写 data/summary/{key}.json",
            f"运行 python app/finalize.py --bvid {key}",
        ],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="课程助手 · 巡检")
    ap.add_argument("--force", action="store_true", help="忽略去重强制处理")
    ap.add_argument("--bvid", help="指定 BV 号")
    ap.add_argument("--url", help="指定视频链接")
    ap.add_argument("--list", action="store_true", help="列出已收录视频")
    ap.add_argument("--schema", action="store_true", help="打印 summary JSON 契约")
    args = ap.parse_args()

    if args.schema:
        stdout_json({"summary_schema": SCHEMA, "required": ["bvid", "subject", "one_liner",
                                                            "overview", "key_points",
                                                            "timeline", "terms"]})
        return 0

    if args.list:
        st = _state()
        rows = [{"bvid": k, **v} for k, v in st["videos"].items()]
        stdout_json({"count": len(rows), "last_patrol": st.get("last_patrol"), "videos": rows})
        return 0

    result = patrol(force=args.force, bvid=args.bvid, url=args.url)
    stdout_json(result)
    return 0 if result.get("status") in ("new", "silent") else 1


if __name__ == "__main__":
    raise SystemExit(main())
