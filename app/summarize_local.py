"""本地总结引擎：不依赖任何模型，把字幕/弹幕/评论/简介整理成结构化 summary。

定位说明（重要）：
  WorkBuddy 会话生成的是「理解型笔记」，能提炼概念、解释原理；
  本引擎生成的是「实录型笔记」——优先用字幕还原讲解脉络，缺字幕时按时间轴
  摘录观众的高信息量弹幕与热评。不臆造内容、不做语义推测：永远不会编造，
  但也不会替你做归纳。两者输出同一套 schema，Word 结构完全一致。

取材优先级：字幕 > 弹幕 > 评论 > 简介（前一级为空才降级）。
"""
from __future__ import annotations

import re
from collections import Counter

from . import classify as cls
from .common import sec_to_ts

TECH_HINTS = [
    "函数", "指针", "算法", "数据", "内存", "结构", "代码", "变量", "循环", "结点", "节点",
    "链表", "模型", "工具", "指令", "权限", "插件", "技能", "工作区", "配置", "安装", "报错",
    "定义域", "值域", "映射", "自变量", "因变量", "反函数", "导数", "极限", "积分", "矩阵",
    "token", "API", "Key", "堆", "栈", "malloc", "new", "delete", "free", "next", "NULL",
]
GENERIC = {"为什么", "因为", "其实", "注意", "区别", "相当于", "指的是", "记得", "考试", "考点",
           "老师", "同学", "大家", "这里", "这个", "那个", "可以", "没有", "觉得"}
EMO_POS = ["清楚", "懂了", "明白", "牛逼", "牛", "好", "棒", "神", "感谢", "谢谢", "舒服", "救命"]
EMO_NEG = ["难", "不懂", "没懂", "懵", "听不懂", "跟不上", "太快", "糊", "晕", "水"]
JUNK = re.compile(r"^(哈+|w+|W+|m+|1+|-+|\++|[。，、!？.?,~～…\s]+|[【】\[\]]+)$")


# ---------------- 文本工具 ----------------
def _clean_danmaku(items: list[dict]) -> list[dict]:
    out = []
    for d in items:
        t = (d.get("text") or "").strip()
        if len(t) < 4 or JUNK.match(t) or len(set(t)) <= 2:
            continue
        out.append({"t": d["t"], "text": t[:160]})
    return out


def _is_content(text: str) -> bool:
    """是否携带可摘录内容（而不是纯情绪/闲聊）。"""
    if re.search(r"[A-Za-z]{3,}", text):
        return True
    if any(w in text for w in TECH_HINTS):
        return True
    return bool(re.search(r"[：:→=]|->", text) and len(text) >= 10)


def _score(text: str) -> int:
    s = 0
    if 12 <= len(text) <= 90:
        s += 2
    elif len(text) > 90:
        s += 1
    s += sum(1 for w in TECH_HINTS if w in text)
    if re.search(r"[A-Za-z]{3,}", text):
        s += 1
    if any(p in text for p in ("→", "->", "()", "=", ";")):
        s += 1
    if re.search(r"哈{2,}|啊{2,}|[!！]{2,}", text):
        s -= 2
    return s


def _hot_tokens(texts: list[str], limit: int = 12) -> list[str]:
    cnt = Counter()
    for t in texts:
        for w in re.findall(r"[A-Za-z][A-Za-z_+#]{2,}", t):
            cnt[w] += 1
        for w in TECH_HINTS:
            if w not in GENERIC and w in t:
                cnt[w] += 1
    return [w for w, c in cnt.most_common(limit) if c >= 2]


def _topic_of(texts: list[str], subject: str) -> str:
    words = cls.SUBJECTS.get(subject, [])
    cnt = Counter()
    for t in texts:
        for w in words:
            if w in t:
                cnt[w] += 1
    if cnt:
        return cnt.most_common(1)[0][0]
    return ""


def _first_clause(text: str, n: int = 18) -> str:
    head = re.split(r"[，。；、,;:：!?！？]", text.strip())[0]
    return (head or text)[:n].strip()


# ---------------- 字幕通道（最可靠） ----------------
def _from_subtitles(lines: list[dict], duration: int) -> tuple[list[dict], list[dict]]:
    cleaned = [(float(l.get("from") or 0), (l.get("text") or "").strip()) for l in lines]
    cleaned = [(t, s) for t, s in cleaned if s]
    if not cleaned:
        return [], []

    total = max(duration, int(cleaned[-1][0]) + 30)
    seg_n = 8 if total > 480 else 5
    seg_len = total / seg_n

    timeline, key_points = [], []
    for i in range(seg_n):
        lo, hi = i * seg_len, (i + 1) * seg_len
        seg = [(t, s) for t, s in cleaned if lo <= t < hi]
        if not seg:
            continue
        merged = "".join(s for _, s in seg).replace(" ", "")
        if len(merged) < 12:
            continue
        # 段落主题：用该段最靠前的一句短句，避免用完整长句当标题
        head = seg[0][1]
        timeline.append({
            "range": f"{sec_to_ts(int(lo))}-{sec_to_ts(int(min(hi, total)))}",
            "topic": _first_clause(head, 16) or f"第 {i + 1} 段",
            "points": [s for _, s in seg[:2]] + ([merged[:70] + "…"] if len(merged) > 70 else []),
        })
        # 知识点：每段取信息量最高的一句（长度 12-60 优先，含术语加分）
        cands = sorted(seg, key=lambda x: -(_score(x[1]) + (2 if 12 <= len(x[1]) <= 60 else 0)))
        t_best, s_best = cands[0]
        explain = s_best if len(s_best) >= 20 else merged[:120]
        key_points.append({
            "name": _first_clause(s_best, 20),
            "explain": explain[:200],
            "timestamp": sec_to_ts(int(t_best)),
            "branch": "",
        })
    return key_points, timeline


# ---------------- 弹幕通道 ----------------
def _from_danmaku(dm: list[dict], duration: int, subject: str) -> tuple[list[dict], list[dict]]:
    if not dm:
        return [], []
    scored = sorted(dm, key=lambda d: -_score(d["text"]))
    good = [d for d in scored if _score(d["text"]) >= 3 and _is_content(d["text"])]
    if not good:
        good = [d for d in scored if len(d["text"]) >= 14][:20]
    if not good:
        return [], []

    seg_n = 8
    seg_len = duration / seg_n
    timeline, used = [], set()
    for i in range(seg_n):
        lo, hi = int(i * seg_len), int((i + 1) * seg_len)
        bucket = [d for d in dm if lo <= d["t"] < hi]
        if not bucket:
            continue
        picked = []
        for d in sorted(bucket, key=lambda x: -_score(x["text"])):
            if d["text"] in used or not _is_content(d["text"]):
                continue
            picked.append(d)
            used.add(d["text"])
            if len(picked) >= 3:
                break
        if not picked:
            continue
        timeline.append({
            "range": f"{sec_to_ts(lo)}-{sec_to_ts(min(hi, duration))}",
            "topic": _topic_of([d["text"] for d in bucket], subject) or "课堂实录",
            "points": [d["text"][:70] for d in picked],
        })

    cands = [d for d in good if _is_content(d["text"])]
    decl = [d for d in cands if not re.search(r"[？?]\s*$|吗\s*$|呢\s*$", d["text"])]
    pool = decl if len(decl) >= 6 else cands
    key_points, seen = [], set()
    WEAK = ("总的来说", "所以", "然后", "就是", "在这个", "前面", "这里", "那么", "反正")
    for d in pool:
        text = d["text"]
        norm = re.sub(r"[\s，。；、,;:：!！?？…~—\-.]+", "", text)[:10]
        if not norm or norm in seen or text.startswith(WEAK):
            continue
        seen.add(norm)
        key_points.append({
            "name": _first_clause(text),
            "explain": text,
            "timestamp": sec_to_ts(int(d["t"])),
            "branch": _topic_of([text], subject) or "课堂实录",
        })
        if len(key_points) >= 10:
            break
    key_points.sort(key=lambda x: x["timestamp"])
    return key_points, timeline


# ---------------- 主入口 ----------------
def build_summary(raw: dict, subject_name: str, is_new_subject: bool) -> dict:
    duration = max(60, int(raw.get("duration") or 0))
    dm = _clean_danmaku((raw.get("danmaku") or {}).get("items") or [])
    comments = (raw.get("comments") or {}).get("items") or []
    desc = (raw.get("desc") or "").strip()
    tags = raw.get("tags") or []
    title = raw.get("title", "")
    sub_lines = (raw.get("subtitle") or {}).get("lines") or []
    source = "字幕"

    key_points, timeline = _from_subtitles(sub_lines, duration)
    if len(key_points) < 3:
        dm_points, dm_timeline = _from_danmaku(dm, duration, subject_name)
        if len(dm_points) > len(key_points):
            key_points, source = dm_points, "弹幕"
        if not timeline or len(dm_timeline) > len(timeline):
            timeline = dm_timeline or timeline

    # 兜底：字幕与弹幕都不足时，用简介/评论撑住结构，绝不留空
    if not key_points:
        source = "简介与评论"
        text = desc or (comments[0]["text"] if comments else "") or title
        key_points = [{
            "name": _first_clause(text or "本期内容"),
            "explain": (text or "该视频没有可用字幕与有效弹幕，仅收录基础信息。")[:200],
            "timestamp": "00:00",
            "branch": "课堂实录",
        }]
    if not timeline:
        timeline = [{
            "range": f"00:00-{sec_to_ts(duration)}",
            "topic": "整段视频",
            "points": [(desc or "无字幕与弹幕记录，建议直接观看。")[:70]],
        }]
    for kp in key_points:
        if not kp.get("branch"):
            kp["branch"] = _topic_of([kp.get("name", "") + kp.get("explain", "")],
                                     subject_name) or "课堂实录"

    # 高频重复弹幕
    rep = Counter(d["text"] for d in dm if 2 <= len(d["text"]) <= 24)
    hot_words = [{"word": w, "count": c} for w, c in rep.most_common(12) if c >= 3]

    # 情绪
    joined = " ".join(d["text"] for d in dm)
    pos = sum(joined.count(w) for w in EMO_POS)
    neg = sum(joined.count(w) for w in EMO_NEG)
    mood = ("整体认可度高" if pos > neg * 1.5
            else ("困惑与认可并存" if neg else "情绪中性，以跟练记录为主"))

    top_comments = sorted(comments, key=lambda c: -(c.get("like") or 0))
    consensus = [c["text"][:100] for c in top_comments[:3]]
    controversy = [c["text"][:100] for c in top_comments
                   if re.search(r"但|不过|其实|反而|不认同|没必要", c["text"])][:2]

    term_words = _hot_tokens([d["text"] for d in dm] + [l.get("text", "") for l in sub_lines[:200]] + tags, 10)
    terms = [{"term": w, "meaning": "视频中反复出现的关键词，可作为检索与复习的锚点"}
             for w in term_words]

    peak = None
    if dm:
        buckets = Counter(int(d["t"] // (duration / 10 or 1)) for d in dm)
        k = buckets.most_common(1)[0][0]
        peak = f"{sec_to_ts(int(k * duration / 10))} 附近"

    overview = [f"本期《{title}》时长 {raw.get('duration_str','未知')}，"
                f"UP 主 {raw.get('up','未知')}，采集弹幕 "
                f"{(raw.get('danmaku') or {}).get('total',0)} 条、评论 "
                f"{(raw.get('comments') or {}).get('total',0)} 条。"
                f"笔记主体来自{source}。"]
    if peak:
        overview.append(f"弹幕最密集的时段在 {peak}，通常对应课程的重点或难点。")
    if desc:
        overview.append("视频简介：" + desc[:110].replace("\n", " "))
    if consensus:
        overview.append("最高赞评论认为：" + consensus[0][:70])
    overview.append("说明：本笔记由本地规则引擎生成（WorkBuddy 未运行），"
                    "按时间轴直接摘录原文，不含模型归纳；如需概念解释与知识串联，"
                    "请在 WorkBuddy 中重新生成。")

    plain_title = title.replace("《", "").replace("》", "")
    one_liner = (plain_title[:30] + ("…" if len(plain_title) > 30 else "")
                 + f" · {source}实录要点")

    quiz = [{"q": f"{kp['timestamp']} 处讲了什么？", "a": kp["explain"][:120]}
            for kp in key_points[:5]]

    path = [
        {"stage": "第 1 步 · 通读时间轴", "goal": "把握整体结构",
         "action": "先看「三、时间轴逐段精讲」，建立段落印象，不要一上来抠细节。"},
        {"stage": "第 2 步 · 挑重点段", "goal": "定位真正需要精看的部分",
         "action": (f"从弹幕最密集的 {peak} 入手，回看原视频对应位置。"
                    if peak else "按知识点列表逐个回看原视频对应位置。")},
        {"stage": "第 3 步 · 跟练要点", "goal": "把别人的坑变成自己的经验",
         "action": "把「二、核心知识点」里提到的细节，回到视频里自己复现一遍。"},
        {"stage": "第 4 步 · 用评论验证", "goal": "补齐盲区",
         "action": "读评论区的共识与争议，与自己的理解冲突处即为复习重点。"},
    ]

    return {
        "bvid": raw.get("bvid"),
        "subject": {"name": subject_name, "is_new": is_new_subject, "confidence": 0.5},
        "generated_by": "local_rules",
        "one_liner": one_liner,
        "overview": " ".join(overview),
        "key_points": key_points,
        "timeline": timeline,
        "terms": terms,
        "danmaku": {
            "hot_words": hot_words,
            "mood": mood,
            "samples": [d["text"] for d in dm[:6]],
        },
        "comments": {
            "consensus": consensus,
            "controversy": controversy,
            "samples": [{"text": c["text"][:120], "like": c.get("like", 0)}
                        for c in top_comments[:4]],
        },
        "path": path,
        "quiz": quiz,
        "further": [f"平台标签：{t}" for t in tags[:6]] or ["回看视频对应时间点"],
    }
