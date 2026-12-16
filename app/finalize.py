"""收尾：消费 summary JSON → 更新知识地图/学习手册 → 渲染 Word。

用法：
  python app/finalize.py --bvid BV1xx
  python app/finalize.py --bvid BV1xx --dry-run    # 只校验不写盘
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import mapstore, render_docx  # noqa: E402
from app.common import (DATA_PENDING, DATA_RAW, DATA_SUMMARY, STATE_PATH,  # noqa: E402
                        load_json, log, now_str, save_json, stdout_json)
from app.schema import validate  # noqa: E402


def finalize(bvid: str, dry_run: bool = False) -> dict:
    raw_path = DATA_RAW / f"{bvid}.json"
    sm_path = DATA_SUMMARY / f"{bvid}.json"
    if not raw_path.exists():
        return {"status": "error", "error": f"缺少原始数据 {raw_path}"}
    if not sm_path.exists():
        return {"status": "error",
                "error": f"缺少总结文件 {sm_path}，请先按 --schema 产出该文件"}

    raw = load_json(raw_path, {})
    summary = load_json(sm_path, {})
    problems = validate(summary)
    if problems:
        return {"status": "error", "stage": "validate", "problems": problems}

    subject = summary["subject"]["name"]
    is_new_subject = not mapstore.exists(subject)

    idx, first_time = mapstore.upsert(subject, raw, summary)
    if dry_run:
        return {"status": "dry_run_ok", "subject": subject,
                "is_new_subject": is_new_subject, "first_time_video": first_time}

    files = mapstore.write_subject(subject, idx, is_new_subject)
    docx_path = render_docx.render(raw, summary)

    st = load_json(STATE_PATH, {})
    rec = st.setdefault("videos", {}).setdefault(bvid, {})
    rec.update({
        "content_id": raw.get("content_id"),
        "title": raw.get("title"),
        "subject": subject,
        "status": "done",
        "docx": str(docx_path),
        "summarized_at": now_str(),
        "points": len(summary.get("key_points") or []),
    })
    st["last_finalize"] = now_str()
    save_json(STATE_PATH, st)

    brief = DATA_PENDING / f"{bvid}.md"
    if brief.exists():
        done_dir = DATA_PENDING / "done"
        done_dir.mkdir(parents=True, exist_ok=True)
        brief.replace(done_dir / brief.name)

    log(f"完成 {bvid} → {docx_path.name}（学科 {subject}）")
    return {
        "status": "done",
        "bvid": bvid,
        "title": raw.get("title"),
        "subject": subject,
        "is_new_subject": is_new_subject,
        "docx": str(docx_path),
        "knowledge_map": files["map"],
        "handbook": files["handbook"],
        "points": len(summary.get("key_points") or []),
        "pages_hint": "详见 Word",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="课程助手 · 生成知识地图与 Word 笔记")
    ap.add_argument("--bvid", required=True)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    result = finalize(args.bvid, dry_run=args.dry_run)
    stdout_json(result)
    return 0 if result.get("status") in ("done", "dry_run_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
