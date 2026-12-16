"""Word 笔记渲染器（详尽版 6-10 页）。

输入：raw（采集数据） + summary（模型产出的结构化总结）
输出：output/笔记/<学科>/<标题>_<bvid>.docx
"""
from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .common import OUTPUT, content_key, now_str, safe_filename

FONT_CN = "微软雅黑"
ACCENT = RGBColor(0x0F, 0x6E, 0x56)      # 深青
ACCENT_LIGHT = "E1F5EE"
DARK = RGBColor(0x22, 0x22, 0x22)
GRAY = RGBColor(0x5F, 0x5E, 0x5A)


# ---------------- 基础样式 ----------------
def _cn(target, name: str = FONT_CN) -> None:
    """把字体同时写入 ascii/hAnsi/eastAsia，避免中文回落成宋体。"""
    try:
        target.font.name = name
    except Exception:
        pass
    el = getattr(target, "_element", None)
    if el is None:
        el = getattr(target, "element", None)
    if el is None:
        return
    rpr = el.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), name)


def _init_styles(doc: Document) -> None:
    normal = doc.styles["Normal"]
    _cn(normal)
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = DARK
    pf = normal.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.MULTIPLE
    pf.line_spacing = 1.45
    pf.space_after = Pt(4)

    for lvl, size in ((1, 17), (2, 13.5), (3, 11.5)):
        st = doc.styles[f"Heading {lvl}"]
        _cn(st)
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = ACCENT
        st.paragraph_format.space_before = Pt(14 if lvl == 1 else 10)
        st.paragraph_format.space_after = Pt(6)

    sec = doc.sections[0]
    sec.top_margin = Cm(2.2)
    sec.bottom_margin = Cm(2.0)
    sec.left_margin = Cm(2.4)
    sec.right_margin = Cm(2.4)


def _p(doc, text="", *, size=10.5, bold=False, color=DARK, align=None,
       space_after=4, italic=False, indent=None):
    p = doc.add_paragraph()
    if align is not None:
        p.alignment = align
    p.paragraph_format.space_after = Pt(space_after)
    if indent:
        p.paragraph_format.left_indent = Cm(indent)
    r = p.add_run(text)
    _cn(r)
    r.font.size = Pt(size)
    r.bold = bold
    r.italic = italic
    r.font.color.rgb = color
    return p


def _bullet(doc, text: str, *, bold_prefix: str = "", size=10.5):
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.line_spacing = 1.4
    r0 = p.add_run("· ")
    _cn(r0)
    r0.font.size = Pt(size)
    r0.font.color.rgb = ACCENT
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        _cn(rb)
        rb.font.size = Pt(size)
        rb.bold = True
    r = p.add_run(text)
    _cn(r)
    r.font.size = Pt(size)
    r.font.color.rgb = DARK
    return p


def _shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def _table(doc, headers: list[str], rows: list[list[str]], widths: list[float]):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.width = Cm(widths[i])
        cell.text = ""
        para = cell.paragraphs[0]
        para.paragraph_format.space_after = Pt(2)
        r = para.add_run(h)
        _cn(r)
        r.bold = True
        r.font.size = Pt(10)
        r.font.color.rgb = RGBColor(0x08, 0x50, 0x41)
        _shade(cell, ACCENT_LIGHT)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            if i >= len(cells):
                break
            cell = cells[i]
            cell.width = Cm(widths[i])
            cell.text = ""
            para = cell.paragraphs[0]
            para.paragraph_format.space_after = Pt(2)
            para.paragraph_format.line_spacing = 1.3
            r = para.add_run(str(val))
            _cn(r)
            r.font.size = Pt(9.5)
            r.font.color.rgb = DARK
    # 表后留白
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def _rule(doc, color: str = "0F6E56", size: int = 8):
    p = doc.add_paragraph()
    p_pr = p._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), color)
    borders.append(bottom)
    p_pr.append(borders)


def _page_number_footer(doc: Document) -> None:
    footer = doc.sections[0].footer
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("课程助手 · 第 ")
    _cn(r)
    r.font.size = Pt(8.5)
    r.font.color.rgb = GRAY
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    p._p.append(fld)
    r2 = p.add_run(" 页")
    _cn(r2)
    r2.font.size = Pt(8.5)
    r2.font.color.rgb = GRAY


# ---------------- 各章节 ----------------
def _cover(doc, raw: dict, summary: dict) -> None:
    doc.add_paragraph().paragraph_format.space_after = Pt(60)
    _p(doc, "课 程 学 习 笔 记", size=11, color=ACCENT,
       align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    _p(doc, raw.get("title", "未命名课程"), size=24, bold=True,
       align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    _rule(doc)
    _p(doc, summary.get("one_liner", ""), size=11.5, color=GRAY,
       align=WD_ALIGN_PARAGRAPH.CENTER, space_after=30)

    stats = raw.get("stats") or {}
    meta = [
        ["学科", summary["subject"].get("name", "")],
        ["UP 主", raw.get("up", "")],
        ["时长", raw.get("duration_str", "")],
        ["平台 / 内容 ID", f"{raw.get('platform','')} / {raw.get('bvid','')}"],
        ["分区", raw.get("tname", "")],
        ["数据量", f"弹幕 {stats.get('danmaku', 0)} · 评论 {stats.get('reply', 0)} · "
                   f"播放 {stats.get('view', 0)}"],
        ["原视频", raw.get("watch_url", "")],
        ["生成时间", now_str()],
    ]
    _table(doc, ["项目", "内容"], meta, [3.0, 12.5])
    doc.add_page_break()


def _section_overview(doc, raw: dict, summary: dict) -> None:
    doc.add_heading("一、课程速览", level=1)
    _p(doc, summary.get("overview", ""), space_after=8)
    if raw.get("desc"):
        _p(doc, "视频简介原文", size=10, bold=True, color=ACCENT, space_after=2)
        desc = raw["desc"].strip().replace("\r", "")
        _p(doc, desc[:600] + ("……" if len(desc) > 600 else ""), size=9.5, color=GRAY)


def _section_points(doc, summary: dict) -> None:
    doc.add_heading("二、核心知识点", level=1)
    points = summary.get("key_points") or []
    if not points:
        _p(doc, "（无）", color=GRAY)
        return
    for i, kp in enumerate(points, 1):
        ts = f"｜{kp.get('timestamp')}" if kp.get("timestamp") else ""
        _p(doc, f"{i}. {kp.get('name','')}{ts}", size=11.5, bold=True, space_after=2)
        _p(doc, kp.get("explain", ""), indent=0.5, space_after=8)


def _section_timeline(doc, summary: dict) -> None:
    doc.add_heading("三、时间轴逐段精讲", level=1)
    rows = []
    for seg in summary.get("timeline") or []:
        pts = "；".join(seg.get("points") or [])
        rows.append([seg.get("range", ""), seg.get("topic", ""), pts])
    if rows:
        _table(doc, ["时间段", "讲什么", "这一段的关键要点"], rows, [2.8, 4.2, 8.5])
    else:
        _p(doc, "（无）", color=GRAY)


def _section_terms(doc, summary: dict) -> None:
    doc.add_heading("四、术语表", level=1)
    rows = [[t.get("term", ""), t.get("meaning", "")] for t in summary.get("terms") or []]
    if rows:
        _table(doc, ["术语", "释义"], rows, [4.5, 11.0])
    else:
        _p(doc, "（无）", color=GRAY)


def _section_danmaku(doc, raw: dict, summary: dict) -> None:
    doc.add_heading("五、弹幕里的真实反馈", level=1)
    dm = summary.get("danmaku") or {}
    stat = raw.get("danmaku") or {}
    _p(doc, f"共采集弹幕 {stat.get('total', 0)} 条，采样 {stat.get('sampled', 0)} 条。",
       size=9.5, color=GRAY, space_after=6)
    if dm.get("mood"):
        _bullet(doc, dm["mood"], bold_prefix="整体情绪：")
    hot = dm.get("hot_words") or []
    if hot:
        _p(doc, "高频重复弹幕（通常是观众的共同关注点或梗）", size=10, bold=True,
           color=ACCENT, space_after=2)
        _p(doc, "　".join(f"「{h.get('word')}」×{h.get('count')}" for h in hot[:12]),
           size=9.5, indent=0.4)
    for s in (dm.get("samples") or [])[:6]:
        _bullet(doc, s)


def _section_comments(doc, summary: dict) -> None:
    doc.add_heading("六、评论区的共识与争议", level=1)
    cm = summary.get("comments") or {}
    for title, key in (("共识", "consensus"), ("争议", "controversy")):
        items = cm.get(key) or []
        if items:
            _p(doc, title, size=10, bold=True, color=ACCENT, space_after=2)
            for it in items:
                _bullet(doc, it)
    samples = cm.get("samples") or []
    if samples:
        _p(doc, "代表性评论", size=10, bold=True, color=ACCENT, space_after=2)
        for s in samples[:5]:
            like = f"（赞 {s.get('like')}）" if s.get("like") else ""
            _p(doc, f"“{s.get('text','')}”{like}", size=9.5, indent=0.5,
               color=GRAY, space_after=4)


def _section_path(doc, summary: dict) -> None:
    doc.add_heading("七、学习路径建议", level=1)
    rows = [[p.get("stage", ""), p.get("goal", ""), p.get("action", "")]
            for p in summary.get("path") or []]
    if rows:
        _table(doc, ["阶段", "目标", "具体做什么"], rows, [3.2, 4.5, 7.8])
    else:
        _p(doc, "（无）", color=GRAY)


def _section_quiz(doc, summary: dict) -> None:
    doc.add_heading("八、自测题", level=1)
    quiz = summary.get("quiz") or []
    for i, q in enumerate(quiz, 1):
        _p(doc, f"{i}. {q.get('q','')}", space_after=2)
        _p(doc, f"答：{q.get('a','')}", size=9.5, color=GRAY, indent=0.5, space_after=8)
    if not quiz:
        _p(doc, "（无）", color=GRAY)


def _section_further(doc, summary: dict) -> None:
    doc.add_heading("九、延伸阅读", level=1)
    items = summary.get("further") or []
    for it in items:
        _bullet(doc, it)
    doc.add_paragraph()
    _rule(doc, color="D3D1C7", size=6)
    if summary.get("generated_by") == "local_rules":
        note = ("本笔记由「课程助手」本地规则引擎生成（WorkBuddy 未运行）：要点按时间轴摘录自"
                "观众弹幕与评论，未经模型归纳。如需概念解释与知识串联，请在 WorkBuddy 中重新生成。")
    else:
        note = ("本笔记由「课程助手」自动生成：视频信息与弹幕评论来自平台公开接口，"
                "知识点与学习路径由 WorkBuddy 结合字幕、弹幕与评论整理。")
    _p(doc, note, size=8.5, color=GRAY, align=WD_ALIGN_PARAGRAPH.CENTER)


def render(raw: dict, summary: dict) -> Path:
    subject = summary["subject"].get("name") or "未分类"
    doc = Document()
    _init_styles(doc)
    _page_number_footer(doc)

    _cover(doc, raw, summary)
    _section_overview(doc, raw, summary)
    _section_points(doc, summary)
    _section_timeline(doc, summary)
    _section_terms(doc, summary)
    _section_danmaku(doc, raw, summary)
    _section_comments(doc, summary)
    _section_path(doc, summary)
    _section_quiz(doc, summary)
    _section_further(doc, summary)

    folder = OUTPUT / subject
    folder.mkdir(parents=True, exist_ok=True)
    stem = content_key(raw.get("content_id") or raw.get("bvid") or "")
    name = f"{safe_filename(raw.get('title','课程'))}_{stem}.docx"
    path = folder / name
    doc.save(path)
    return path
