"""知识地图 / 学习手册引擎。

数据与展示分离：
  data/knowledge/<学科>.json  结构化索引（唯一事实来源）
  knowledge/<学科>/知识地图.md 由索引渲染（每次全量重写，保证永远一致）
  knowledge/<学科>/学习手册.md 新学科自动生成，之后随收录课次滚动更新
"""
from __future__ import annotations

from .classify import SUBJECTS
from .common import (DATA_KNOWLEDGE, KNOWLEDGE, load_json, now_str, save_json,
                     today)


def _path(name: str):
    return DATA_KNOWLEDGE / f"{name}.json"


def load_subject(name: str) -> dict:
    idx = load_json(_path(name), {})
    if not idx:
        idx = {"subject": name, "created": today(), "videos": []}
    idx.setdefault("videos", [])
    return idx


def exists(name: str) -> bool:
    return _path(name).exists() or (KNOWLEDGE / name).exists()


def _branch_of(point: dict, subject: str) -> str:
    """知识点归入哪个分支：模型给了 branch 就用它的，否则按学科关键词推断。"""
    explicit = (point.get("branch") or "").strip()
    if explicit:
        return explicit
    words = SUBJECTS.get(subject, [])
    text = f"{point.get('name','')} {point.get('explain','')}"
    best, best_n = "综合", 0
    for w in words:
        n = text.count(w)
        if n > best_n:
            best, best_n = w, n
    return best


def upsert(subject: str, raw: dict, summary: dict) -> tuple[dict, bool]:
    """写入/更新一个课次，返回 (索引, 是否首次收录该视频)。"""
    idx = load_subject(subject)
    bvid = summary.get("bvid") or raw.get("bvid")
    points = []
    for kp in summary.get("key_points") or []:
        points.append({
            "name": (kp.get("name") or "").strip(),
            "explain": (kp.get("explain") or "").strip(),
            "timestamp": (kp.get("timestamp") or "").strip(),
            "branch": _branch_of(kp, subject),
        })
    record = {
        "bvid": bvid,
        "title": raw.get("title", ""),
        "up": raw.get("up", ""),
        "duration": raw.get("duration_str", ""),
        "watch_url": raw.get("watch_url", ""),
        "tname": raw.get("tname", ""),
        "tags": (raw.get("tags") or [])[:8],
        "one_liner": summary.get("one_liner", ""),
        "points": points,
        "added": today(),
        "updated": now_str(),
    }

    first = True
    for i, v in enumerate(idx["videos"]):
        if v.get("bvid") == bvid:
            record["added"] = v.get("added", record["added"])
            idx["videos"][i] = record
            first = False
            break
    if first:
        idx["videos"].append(record)

    idx["updated"] = now_str()
    save_json(_path(subject), idx)
    return idx, first


def render_map(idx: dict) -> str:
    subject = idx["subject"]
    videos = idx["videos"]
    total_points = sum(len(v["points"]) for v in videos)
    lines = [
        f"# {subject} · 知识地图",
        "",
        f"> 视频 {len(videos)} 个 ｜ 知识点 {total_points} 条 ｜ 最近更新 {idx.get('updated','')}",
        "",
        "## 一、知识分支",
        "",
    ]
    branches: dict[str, list] = {}
    for v in videos:
        for p in v["points"]:
            branches.setdefault(p["branch"], []).append((p, v))
    if not branches:
        lines.append("_（暂无知识点）_")
    for b, items in sorted(branches.items(), key=lambda kv: -len(kv[1])):
        lines.append(f"### {b}（{len(items)} 个知识点）")
        seen = set()
        for p, v in items:
            if p["name"] in seen:
                continue
            seen.add(p["name"])
            ts = f" · {p['timestamp']}" if p["timestamp"] else ""
            lines.append(f"- **{p['name']}**{ts} — 《{v['title']}》")
        lines.append("")

    lines += ["## 二、课次清单", "",
              "| # | 视频 | UP 主 | 时长 | 知识点 | 收录 |",
              "|---|---|---|---|---|---|"]
    for i, v in enumerate(videos, 1):
        title = v["title"].replace("|", "｜")
        lines.append(f"| {i} | [{title}]({v['watch_url']}) | {v['up']} | "
                     f"{v['duration']} | {len(v['points'])} | {v.get('added','')} |")
    lines.append("")

    lines += ["## 三、知识点明细", ""]
    for v in videos:
        lines.append(f"### 《{v['title']}》")
        if v.get("one_liner"):
            lines.append(f"*{v['one_liner']}*")
        lines.append("")
        for p in v["points"]:
            ts = f"`{p['timestamp']}` " if p["timestamp"] else ""
            lines.append(f"- {ts}**{p['name']}**：{p['explain']}")
        lines.append("")
    return "\n".join(lines)


def render_handbook(idx: dict) -> str:
    subject = idx["subject"]
    videos = idx["videos"]
    covered = {p["branch"] for v in videos for p in v["points"]}
    all_words = SUBJECTS.get(subject, [])[:16]
    gaps = [w for w in all_words if w not in covered][:12]

    lines = [
        f"# {subject} · 学习手册",
        "",
        f"> 自动生成于 {idx.get('created', today())} ｜ 已收录 {len(videos)} 个课次 ｜ "
        f"更新 {idx.get('updated','')}",
        "",
        "## 一、学科全景",
        "",
        f"本学科在本工具中的核心概念簇：{('、'.join(all_words)) or '待补充'}。",
        "",
        "## 二、建议学习路线",
        "",
        "| 阶段 | 目标 | 做什么 |",
        "|---|---|---|",
        f"| 1 入门 | 建立整体印象 | 先看 1-2 个导论型课次，能用自己的话说清这个学科解决什么问题 |",
        f"| 2 打底 | 掌握核心概念 | 按知识分支逐个击破，每个概念配 1 个手写例子 |",
        f"| 3 串联 | 形成结构 | 回到知识地图，把分支之间的关系画成图 |",
        f"| 4 输出 | 检验掌握 | 用自测题自检，错题回到对应课次的时间点复看 |",
        "",
        "## 三、已收录课次",
        "",
    ]
    if videos:
        for i, v in enumerate(videos, 1):
            lines.append(f"{i}. [{v['title']}]({v['watch_url']})（{v['duration']}，"
                         f"{len(v['points'])} 个知识点）")
    else:
        lines.append("_（暂无）_")
    lines += ["", "## 四、待补充主题", ""]
    lines += [f"- {g}" for g in gaps] or ["_已覆盖主要概念簇_"]
    lines.append("")
    return "\n".join(lines)


def write_subject(subject: str, idx: dict, is_new: bool) -> dict:
    folder = KNOWLEDGE / subject
    folder.mkdir(parents=True, exist_ok=True)
    map_file = folder / "知识地图.md"
    hand_file = folder / "学习手册.md"
    map_file.write_text(render_map(idx), encoding="utf-8")
    created_handbook = is_new or not hand_file.exists()
    # 手册每次随索引重渲染：路线保持不变，已收录课次与待补主题自动刷新
    hand_file.write_text(render_handbook(idx), encoding="utf-8")
    write_overview()
    return {"map": str(map_file), "handbook": str(hand_file),
            "handbook_created": created_handbook}


def write_overview() -> str:
    rows = ["# 学科总览", "", "| 学科 | 课次 | 知识点 | 最近更新 |", "|---|---|---|---|"]
    for f in sorted(DATA_KNOWLEDGE.glob("*.json")):
        idx = load_json(f, {})
        if not idx:
            continue
        n_v = len(idx.get("videos") or [])
        n_p = sum(len(v.get("points") or []) for v in idx.get("videos") or [])
        rows.append(f"| [{idx.get('subject', f.stem)}]({idx.get('subject', f.stem)}/知识地图.md) "
                    f"| {n_v} | {n_p} | {idx.get('updated','')} |")
    if len(rows) == 4:
        rows.append("| _暂无学科_ | 0 | 0 | - |")
    out = KNOWLEDGE / "学科总览.md"
    out.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return str(out)
