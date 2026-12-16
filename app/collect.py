"""采集与整理：把适配器抓到的原始数据落盘，并生成给模型看的简报。

产物：
  data/raw/<bvid>.json      完整原始数据（字幕 / 弹幕 / 评论 / 元信息）
  data/pending/<bvid>.md    精简简报（模型读这一份，省 token）
"""
from __future__ import annotations

import re
from collections import Counter

from . import classify as cls
from .common import (DATA_PENDING, DATA_RAW, content_key, fmt_duration, now_str,
                     safe_filename, save_json, sec_to_ts, today)


def _hot_danmaku(items: list[dict], limit: int = 15) -> list[dict]:
    """B 站弹幕的「梗」通常表现为同一句话被大量重复。"""
    cnt = Counter(d["text"] for d in items if 2 <= len(d["text"]) <= 24)
    return [{"word": w, "count": c} for w, c in cnt.most_common(limit) if c >= 3]


def build_briefing(raw: dict, subject: dict) -> str:
    sub = raw.get("subtitle") or {}
    dm = raw.get("danmaku") or {}
    cm = raw.get("comments") or {}
    stats = raw.get("stats") or {}
    key = content_key(raw.get("content_id") or raw.get("bvid"))
    lines = [
        f"# 待总结视频：{raw.get('title')}",
        "",
        f"- 内容键（文件名/状态键）：`{key}`",
        f"- 平台 / 内容 ID：{raw.get('platform')} / `{raw.get('content_id')}`",
        f"- UP 主：{raw.get('up')}",
        f"- 时长：{raw.get('duration_str')}（{raw.get('duration')} 秒）",
        f"- 分区 / 标签：{raw.get('tname')} / {', '.join(raw.get('tags') or []) or '无'}",
        f"- 数据：播放 {stats.get('view')} · 弹幕 {stats.get('danmaku')} · 评论 {stats.get('reply')}",
        f"- 链接：{raw.get('watch_url')}",
        f"- 采集时间：{raw.get('fetched_at')}",
        "",
        "## 词表学科判定",
        f"- 结果：{subject.get('name') or '未命中'}（置信度 {subject.get('confidence')}）",
        f"- 命中词：{', '.join(subject.get('matched') or []) or '无'}",
    ]
    if subject.get("alternatives"):
        alts = "、".join(f"{a['name']}({a['score']})" for a in subject["alternatives"])
        lines.append(f"- 次选：{alts}")
    lines += ["", "## 视频简介", (raw.get("desc") or "（无简介）").strip(), ""]

    outline = raw.get("outline") or []
    if len(outline) > 1:
        lines.append(f"## 合集分P目录（共 {raw.get('pages_count')} P，当前第 "
                     f"{raw.get('page_no')} P）")
        for o in outline:
            mark = " ← 本次要总结的" if o.get("page") == raw.get("page_no") else ""
            lines.append(f"P{o.get('page')}｜{o.get('part')}（{o.get('duration')}）{mark}")
        lines.append("")

    if sub.get("lines"):
        lines.append(f"## 字幕（{sub.get('lang')}，共 {len(sub['lines'])} 句）")
        buf, total = [], 0
        for l in sub["lines"]:
            piece = f"[{sec_to_ts(int(l['from']))}] {l['text']}"
            total += len(piece) + 1
            if total > 14000:
                buf.append("……（字幕过长，已截断，完整内容见 raw JSON）")
                break
            buf.append(piece)
        lines += buf + [""]
    else:
        lines += ["## 字幕", "（该视频无可用字幕，请主要依据简介、弹幕与评论进行推断）", ""]

    items = dm.get("items") or []
    if items:
        lines.append(f"## 弹幕（原始 {dm.get('total')} 条，采样 {len(items)} 条）")
        hot = _hot_danmaku(items)
        if hot:
            lines.append("高频重复弹幕：" + "／".join(f"「{h['word']}」×{h['count']}" for h in hot))
        step = max(1, len(items) // 160)
        for d in items[::step][:160]:
            lines.append(f"[{sec_to_ts(int(d['t']))}] {d['text']}")
        lines.append("")

    if cm.get("pinned"):
        lines.append("## 置顶评论")
        for c in cm["pinned"]:
            lines.append(f"- （赞 {c['like']}）{c['text']}")
        lines.append("")
    if cm.get("items"):
        lines.append(f"## 热门评论（总 {cm.get('total')} 条，取赞数前 {min(20, len(cm['items']))} 条）")
        for c in cm["items"][:20]:
            txt = re.sub(r"\s+", " ", c["text"])[:220]
            lines.append(f"- （赞 {c['like']}）{txt}")
        lines.append("")

    lines += [
        "## 你的任务",
        f"1. 阅读以上材料，按 `python app/patrol.py --schema` 的契约，写出 `data/summary/{key}.json`；",
        f"2. 运行 `python app/finalize.py --bvid {key}` 更新知识地图并生成 Word；",
        "3. 把生成的 .docx 用文件卡片呈现给用户，正文只写 3-5 行摘要。",
        "注意：知识点要贴着视频实际讲的内容走，不要泛泛而谈；时间点用弹幕/字幕里出现的真实时刻。",
        "若材料里既无字幕也无分P目录，请在 notes 中说明依据主要来自弹幕与评论，不要编造具体时间点。",
    ]
    return "\n".join(lines)


def collect(adapter, content_id: str) -> dict:
    """抓取 + 分类 + 落盘，返回 raw（含 _subject 字段）。"""
    raw = adapter.fetch(content_id)
    raw.setdefault("content_id", content_id)
    raw["fetched_at"] = now_str()
    subject = cls.classify(raw)
    raw["_subject"] = subject

    key = content_key(raw.get("content_id") or content_id)
    save_json(DATA_RAW / f"{key}.json", raw)

    brief = build_briefing(raw, subject)
    (DATA_PENDING / f"{key}.md").write_text(brief, encoding="utf-8")
    return raw
