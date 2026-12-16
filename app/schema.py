"""学习笔记 summary JSON 的契约定义。

流程约定：
  1) patrol.py 检测到新视频 → 采集原始数据 → 写 data/raw/<bvid>.json
  2) 由 WorkBuddy 会话（吃 WorkBuddy 额度，不用 dsh token）阅读原始数据，
     按本 schema 产出 data/summary/<bvid>.json
  3) finalize.py 消费 summary：更新知识地图 / 学习手册 → 渲染 Word

用 `python app/patrol.py --schema` 可打印本契约。
"""
from __future__ import annotations

SCHEMA = {
    "bvid": "BV 号（字符串）",
    "subject": {
        "name": "学科名，如 计算机",
        "is_new": "bool，是否为全新学科",
        "confidence": "0-1 浮点",
    },
    "one_liner": "一句话概括这期课讲了什么（<=40 字）",
    "overview": "300 字以内的课程概述",
    "key_points": [
        {"name": "知识点名称", "explain": "讲解（80-200 字）", "timestamp": "12:30",
         "branch": "可选：该知识点归属的章节/概念簇，决定它在知识地图里挂到哪个分支"}
    ],
    "timeline": [
        {"range": "00:00-08:30", "topic": "这一段讲什么", "points": ["要点1", "要点2"]}
    ],
    "terms": [{"term": "术语", "meaning": "释义"}],
    "danmaku": {
        "hot_words": [{"word": "词", "count": 3}],
        "mood": "观众情绪判断，如：普遍认可、明显困惑",
        "samples": ["有代表性的弹幕原文"],
    },
    "comments": {
        "consensus": ["评论区的共识"],
        "controversy": ["争议点"],
        "samples": [{"text": "评论原文", "like": 123}],
    },
    "path": [{"stage": "阶段名", "goal": "目标", "action": "具体做什么"}],
    "quiz": [{"q": "问题", "a": "答案"}],
    "further": ["延伸阅读：书名 / 关键词"],
}

REQUIRED = ["bvid", "subject", "one_liner", "overview", "key_points", "timeline", "terms"]


def validate(summary: dict) -> list[str]:
    """返回缺失或类型异常的字段说明，空列表表示通过。"""
    problems = []
    for k in REQUIRED:
        if k not in summary:
            problems.append(f"缺少字段 {k}")
    if problems:
        return problems

    if not isinstance(summary.get("key_points"), list) or not summary["key_points"]:
        problems.append("key_points 必须是非空数组")
    if not isinstance(summary.get("timeline"), list) or not summary["timeline"]:
        problems.append("timeline 必须是非空数组")
    for i, kp in enumerate(summary.get("key_points") or []):
        if not isinstance(kp, dict) or not kp.get("name"):
            problems.append(f"key_points[{i}] 缺少 name")
    for i, tl in enumerate(summary.get("timeline") or []):
        if not isinstance(tl, dict) or not tl.get("range"):
            problems.append(f"timeline[{i}] 缺少 range")
    if not isinstance(summary.get("subject"), dict) or not summary["subject"].get("name"):
        problems.append("subject.name 缺失")
    return problems
