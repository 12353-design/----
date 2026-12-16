"""学科分类：先用本地词表打分（零成本），判不出来才交给模型。

词表打分是本模块的核心：它让 90% 的 B 站课程不需要任何模型调用就能归类，
既省钱也保证「已有学科 → 更新地图」这条路径足够快。
"""
from __future__ import annotations

# 学科 → 关键词（命中即加分，多词命中累计）
SUBJECTS: dict[str, list[str]] = {
    "数学": ["高等数学", "高数", "线性代数", "概率论", "数理统计", "微积分", "极限", "导数",
             "偏导数", "积分", "级数", "矩阵", "特征值", "行列式", "向量空间", "微分方程",
             "数学分析", "复变", "离散数学", "定理", "证明", "拉格朗日", "泰勒", "傅里叶"],
    "物理": ["物理", "力学", "电磁学", "热力学", "量子力学", "相对论", "光学", "波动",
             "牛顿", "麦克斯韦", "薛定谔", "动量", "电场", "磁场", "熵", "刚体", "简谐"],
    "化学": ["化学", "有机化学", "无机化学", "分析化学", "化学键", "反应机理", "摩尔",
             "元素周期", "电化学", "滴定", "催化剂", "高分子", "配位"],
    "生物医学": ["生物", "细胞", "基因", "DNA", "RNA", "蛋白质", "解剖", "生理学", "病理",
                 "药理", "临床", "医学", "护理", "免疫", "神经科学", "遗传", "微生物", "统计遗传"],
    "计算机": ["算法", "数据结构", "Python", "Java", "C语言", "C++", "Golang", "Rust",
               "编程", "代码", "函数调用", "递归", "指针", "链表", "二叉树", "哈希", "队列",
               "栈", "操作系统", "计算机网络", "TCP", "数据库", "SQL", "机器学习", "深度学习",
               "神经网络", "Transformer", "大模型", "前端", "后端", "React", "Vue", "Linux",
               "并发", "多线程", "Git", "爬虫", "分布式", "微服务", "设计模式", "编译原理"],
    "电子电气": ["电路", "模电", "数电", "模拟电子", "数字电子", "单片机", "STM32", "PCB",
                 "放大器", "运算放大器", "电阻", "电容", "电感", "三极管", "MOS管", "嵌入式",
                 "PLC", "信号与系统", "通信原理", "DSP", "FPGA", "电力电子", "电机"],
    "机械": ["机械设计", "机械原理", "材料力学", "理论力学", "齿轮", "轴承", "液压", "气动",
             "工程制图", "CAD", "SolidWorks", "车床", "焊接", "有限元", "热处理"],
    "经济金融": ["经济学", "微观经济", "宏观经济", "供需", "通货膨胀", "货币政策", "GDP",
                 "股票", "基金", "债券", "会计", "财务管理", "金融", "投资", "利率", "期权",
                 "期货", "估值", "财报", "税收", "国际贸易", "博弈论"],
    "英语": ["英语", "四级", "六级", "雅思", "托福", "考研英语", "语法", "单词", "词汇",
             "听力", "口语", "写作", "翻译", "音标", "长难句", "完形", "阅读理解"],
    "考研政治": ["考研政治", "马克思主义", "毛中特", "思修", "近代史纲要", "唯物辩证法",
                 "政治经济学", "时政"],
    "人文历史": ["历史", "哲学", "文学", "心理学", "社会学", "考古", "文物", "国学",
                 "诗词", "宗教", "人类学", "伦理", "逻辑学", "美学"],
    "设计与艺术": ["设计", "配色", "排版", "剪辑", "摄影", "绘画", "手绘", "UI", "UX",
                   "Photoshop", "Premiere", "三维建模", "动画", "构图", "字体"],
    "职场通用": ["简历", "面试", "PPT", "Excel", "Word", "效率", "沟通", "时间管理",
                 "项目管理", "职场", "演讲", "汇报", "写作技巧"],
}

# B 站分区名 → 学科（弱信号，仅当词表无命中时参考）
TNAME_MAP = {
    "数学": "数学", "物理": "物理", "化学": "化学", "生物": "生物医学",
    "计算机技术": "计算机", "编程": "计算机", "机器学习": "计算机", "人工智能": "计算机",
    "经济学": "经济金融", "金融": "经济金融", "英语": "英语", "考研": "考研政治",
    "电子": "电子电气", "机械": "机械", "设计": "设计与艺术", "历史": "人文历史",
    "科学科普": "人文历史",
}


def corpus(raw: dict) -> str:
    parts = [
        raw.get("title", ""), raw.get("desc", ""), raw.get("tname", ""),
        " ".join(raw.get("tags") or []),
    ]
    sub = (raw.get("subtitle") or {}).get("text") or ""
    parts.append(sub[:4000])
    dm = (raw.get("danmaku") or {}).get("items") or []
    parts.append(" ".join(d["text"] for d in dm[:400]))
    cm = (raw.get("comments") or {}).get("items") or []
    parts.append(" ".join(c["text"] for c in cm[:30]))
    return "\n".join(p for p in parts if p)


def classify(raw: dict) -> dict:
    """返回 {name, confidence, matched, alternatives}；无法判定时 name 为 None。"""
    text = corpus(raw)
    low = text.lower()
    scores: dict[str, int] = {}
    hits: dict[str, list[str]] = {}
    for subject, words in SUBJECTS.items():
        hit = [w for w in words if w.lower() in low]
        if hit:
            # 长关键词权重更高，避免「函数」「积分」这类通用词误判
            weight = sum(2 if len(w) >= 4 else 1 for w in hit)
            scores[subject] = weight
            hits[subject] = hit

    if not scores:
        guess = TNAME_MAP.get(raw.get("tname", ""))
        if guess:
            return {"name": guess, "confidence": 0.4, "matched": [f"分区：{raw.get('tname')}"],
                    "alternatives": []}
        return {"name": None, "confidence": 0.0, "matched": [], "alternatives": []}

    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top, top_score = ranked[0]
    second_score = ranked[1][1] if len(ranked) > 1 else 0
    # 置信度：绝对命中量 + 与第二名的差距
    base = min(0.9, 0.35 + 0.06 * top_score)
    gap = 0.08 if second_score and top_score - second_score <= 1 else 0.0
    conf = round(min(0.95, base + (0.0 if gap else 0.05)) - gap, 2)
    return {
        "name": top,
        "confidence": conf,
        "matched": hits[top][:8],
        "alternatives": [{"name": s, "score": v} for s, v in ranked[1:4]],
    }
