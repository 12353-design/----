"""B 站适配器：视频信息 / 字幕 / 弹幕 / 评论 / 标签。

只依赖标准库。所有接口都带 UA + Referer，失败自动重试并在必要时降级：
  字幕缺失 → 用视频简介 + 标签兜底；评论缺失 → 空数组。
"""
from __future__ import annotations

import gzip
import hashlib
import html
import re
import time
import urllib.parse
import zlib
from datetime import datetime

from ..common import fmt_duration, http_get, http_json, log
from .base import Adapter

API = "https://api.bilibili.com"

_MIXIN_TABLE = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

_BV_RE = re.compile(r"(BV[0-9A-Za-z]{10})")
_URL_BV_RE = re.compile(r"bilibili\.com/video/(BV[0-9A-Za-z]{10})")


def _inflate(raw: bytes) -> bytes:
    """B 站弹幕接口返回 deflate 原始流，兼容 gzip/裸流。"""
    for wbits in (-15, 15, 47, 31):
        try:
            return zlib.decompress(raw, wbits)
        except Exception:
            continue
    try:
        return gzip.decompress(raw)
    except Exception:
        return raw


class BilibiliAdapter(Adapter):
    name = "bilibili"
    url_patterns = ("bilibili.com", "b23.tv")

    # ---------- 判断与解析 ----------
    def match(self, url: str, title: str, exe: str) -> bool:
        u = (url or "").lower()
        t = (title or "").lower()
        if "bilibili.com" in u or "b23.tv" in u:
            return True
        return ("bilibili" in t) or ("哔哩哔哩" in t)

    def parse_id(self, url: str, title: str) -> str | None:
        m = _URL_BV_RE.search(url or "")
        if m:
            bvid = m.group(1)
        else:
            m = _BV_RE.search(url or "")
            bvid = m.group(1) if m else None
        if bvid:
            # 合集分P：?p=12 → 只总结正在看的那一P
            pm = re.search(r"[?&]p=(\d+)", url or "")
            return f"{bvid}#p{pm.group(1)}" if pm and pm.group(1) != "1" else bvid
        # 地址栏读不到时，用窗口标题去搜索兜底
        clean = self.clean_title(title)
        if clean:
            return self.search_bvid(clean)
        return None

    @staticmethod
    def clean_title(title: str) -> str:
        t = title or ""
        for junk in ("_哔哩哔哩_bilibili", "- 哔哩哔哩", "_哔哩哔哩", "哔哩哔哩_bilibili",
                     " - Microsoft​ Edge", " - Google Chrome", " - Microsoft Edge"):
            t = t.replace(junk, "")
        t = re.sub(r"\s*[-—|]\s*(Microsoft.*|Google Chrome|Firefox.*)$", "", t)
        t = re.sub(r"^\(\d+\)\s*", "", t)  # 去掉未读计数
        return t.strip(" -—_|")

    def watch_url(self, content_id: str) -> str:
        bvid, page = self._split(content_id)
        return f"https://www.bilibili.com/video/{bvid}" + (f"?p={page}" if page > 1 else "")

    @staticmethod
    def _split(content_id: str) -> tuple[str, int]:
        if "#p" in content_id:
            bvid, p = content_id.split("#p", 1)
            try:
                return bvid, max(1, int(p))
            except ValueError:
                return bvid, 1
        return content_id, 1

    # ---------- 标题兜底搜索（wbi 签名） ----------
    def _mixin_key(self) -> str | None:
        nav = http_json(f"{API}/x/web-interface/nav")
        try:
            wbi = nav["data"]["wbi_img"]
            raw = wbi["img_url"].rsplit("/", 1)[-1].split(".")[0] + \
                  wbi["sub_url"].rsplit("/", 1)[-1].split(".")[0]
            return "".join(raw[i] for i in _MIXIN_TABLE)[:32]
        except Exception:
            return None

    def search_bvid(self, keyword: str) -> str | None:
        mk = self._mixin_key()
        if not mk:
            return None
        params = {"search_type": "video", "keyword": keyword, "page": 1}
        params["wts"] = str(int(datetime.now().timestamp()))
        query = urllib.parse.urlencode(
            sorted(params.items()), quote_via=urllib.parse.quote,
            safe="!'()*",
        )
        params["w_rid"] = hashlib.md5((query + mk).encode()).hexdigest()
        url = f"{API}/x/web-interface/wbi/search/type?" + urllib.parse.urlencode(
            params, quote_via=urllib.parse.quote)
        data = http_json(url)
        try:
            items = data["data"]["result"]
            if not items:
                return None
            best = items[0]
            bvid = best.get("bvid")
            log(f"标题搜索命中：{keyword[:24]} -> {bvid}")
            return bvid
        except Exception:
            log("标题搜索未命中")
            return None

    # ---------- 抓取 ----------
    def fetch(self, content_id: str) -> dict:
        bvid, page_no = self._split(content_id)
        view = http_json(f"{API}/x/web-interface/view?bvid={bvid}")
        if not view or view.get("code") != 0:
            raise RuntimeError(f"视频信息获取失败：{bvid}")

        d = view["data"]
        aid = d["aid"]
        pages = d.get("pages") or []
        page = pages[page_no - 1] if 0 < page_no <= len(pages) else None
        cid = page["cid"] if page else d["cid"]
        duration = page["duration"] if page else d.get("duration", 0)
        title = d.get("title", "")
        if page and len(pages) > 1:
            title = f"{title} · P{page_no} {page.get('part','')}".strip()

        tags = self._tags(bvid)
        subtitle = self._subtitle(aid, cid) or self._subtitle_alt(aid, cid)
        danmaku = self._danmaku(cid)
        comments = self._comments(aid)

        return {
            "platform": "bilibili",
            "bvid": bvid,
            "content_id": content_id,
            "page_no": page_no,
            "aid": aid,
            "cid": cid,
            "title": title,
            "series_title": d.get("title", ""),
            "up": (d.get("owner") or {}).get("name", ""),
            "up_mid": (d.get("owner") or {}).get("mid", 0),
            "duration": duration,
            "duration_str": fmt_duration(duration),
            "pubdate": datetime.fromtimestamp(d.get("pubdate", 0)).strftime("%Y-%m-%d")
            if d.get("pubdate") else "",
            "desc": d.get("desc", ""),
            "tname": d.get("tname", ""),
            "tags": tags,
            "cover": d.get("pic", ""),
            "stats": {
                "view": (d.get("stat") or {}).get("view", 0),
                "danmaku": (d.get("stat") or {}).get("danmaku", 0),
                "reply": (d.get("stat") or {}).get("reply", 0),
                "like": (d.get("stat") or {}).get("like", 0),
            },
            # 分P目录 = 合集天然的大纲，多P时作为内容结构的主要线索
            "outline": [
                {"page": p.get("page"), "part": p.get("part"),
                 "duration": fmt_duration(p.get("duration", 0))}
                for p in pages[:80]
            ],
            "pages_count": len(pages),
            "subtitle": subtitle,
            "danmaku": danmaku,
            "comments": comments,
            "watch_url": self.watch_url(content_id),
        }

    def _tags(self, bvid: str) -> list[str]:
        data = http_json(f"{API}/x/tag/archive/tags?bvid={bvid}")
        try:
            return [t["tag_name"] for t in data["data"]][:20]
        except Exception:
            return []

    def _subtitle(self, aid: int, cid: int) -> dict | None:
        data = http_json(f"{API}/x/player/v2?aid={aid}&cid={cid}")
        try:
            subs = data["data"]["subtitle"]["subtitles"]
        except Exception:
            return None
        if not subs:
            return None
        # 优先中文（人工 > AI）
        prefer = ("zh-Hans", "ai-zh", "zh-CN", "zh-Hant")
        subs_sorted = sorted(
            subs, key=lambda s: prefer.index(s.get("lan"))
            if s.get("lan") in prefer else 99)
        for s in subs_sorted[:2]:
            url = s.get("subtitle_url") or ""
            if url.startswith("//"):
                url = "https:" + url
            if not url:
                continue
            body = http_json(url, referer="https://www.bilibili.com/")
            try:
                lines = [
                    {"from": round(float(x["from"]), 1),
                     "to": round(float(x["to"]), 1),
                     "text": x["content"].strip()}
                    for x in body["body"] if x.get("content", "").strip()
                ]
            except Exception:
                continue
            if lines:
                return {
                    "lang": s.get("lan_doc") or s.get("lan"),
                    "source": "ai" if "ai" in (s.get("lan") or "") else "official",
                    "lines": lines,
                    "text": "\n".join(l["text"] for l in lines),
                }
        return None

    def _subtitle_alt(self, aid: int, cid: int) -> dict | None:
        """旧接口兜底。"""
        data = http_json(
            f"{API}/x/player/wbi/v2?aid={aid}&cid={cid}")
        try:
            subs = data["data"]["subtitle"]["subtitles"]
            if not subs:
                return None
            url = subs[0]["subtitle_url"]
            url = "https:" + url if url.startswith("//") else url
            body = http_json(url)
            lines = [{"from": round(float(x["from"]), 1), "to": round(float(x["to"]), 1),
                      "text": x["content"].strip()}
                     for x in body["body"] if x.get("content", "").strip()]
            if lines:
                return {"lang": "AI 字幕", "source": "ai", "lines": lines,
                        "text": "\n".join(l["text"] for l in lines)}
        except Exception:
            return None
        return None

    def _danmaku(self, cid: int) -> dict:
        raw = http_get(f"{API}/x/v1/dm/list.so?oid={cid}", binary=True)
        if not raw:
            return {"total": 0, "items": [], "note": "弹幕获取失败"}
        text = _inflate(raw).decode("utf-8", errors="replace")
        items = []
        for m in re.finditer(r'<d p="([^"]+)"[^>]*>([^<]*)</d>', text):
            p, body = m.group(1), m.group(2)
            if not body.strip():
                continue
            try:
                t = float(p.split(",")[0])
            except Exception:
                continue
            items.append((t, html.unescape(body.strip())))
        total = len(items)
        # 均匀采样，避免大文件；按时间排序保留上下文感
        if total > 2500:
            step = total / 2500
            items = [items[int(i * step)] for i in range(2500)]
        return {
            "total": total,
            "sampled": len(items),
            "items": [{"t": round(t, 1), "text": s} for t, s in items],
        }

    def _comments(self, aid: int) -> dict:
        """匿名可用的评论接口是 /x/v2/reply/main（游标分页）。
        mode=3 是「热门」，但部分视频热门池为空，需要回退到 mode=2（最新）。"""
        fallback = {"total": 0, "items": [], "pinned": []}
        for mode in (3, 2):
            res = self._comments_mode(aid, mode)
            if res["items"]:
                return res
            if res["pinned"] and not fallback["pinned"]:
                fallback = res
        return fallback

    def _comments_mode(self, aid: int, mode: int) -> dict:
        collected, pinned, total = [], [], 0
        cursor = 0
        for page in range(3):
            payload = None
            for attempt in range(2):
                data = http_json(
                    f"{API}/x/v2/reply/main?type=1&oid={aid}&mode={mode}"
                    f"&next={cursor}&ps=20")
                if data and data.get("code") == 0 and data.get("data"):
                    payload = data["data"]
                    break
                if attempt == 0:
                    time.sleep(1.2)
            if not payload:
                break
            cur = payload.get("cursor") or {}
            total = max(total, cur.get("all_count") or 0)
            if page == 0:
                for r in payload.get("top_replies") or payload.get("top") or []:
                    try:
                        pinned.append({"user": (r.get("member") or {}).get("uname", ""),
                                       "text": (r.get("content") or {}).get("message", ""),
                                       "like": r.get("like", 0),
                                       "rcount": r.get("rcount", 0)})
                    except Exception:
                        continue
            got = 0
            for r in payload.get("replies") or []:
                msg = ((r.get("content") or {}).get("message") or "").strip()
                if not msg:
                    continue
                got += 1
                collected.append({
                    "user": (r.get("member") or {}).get("uname", ""),
                    "text": msg,
                    "like": r.get("like", 0),
                    "rcount": r.get("rcount", 0),
                })
            if got == 0 or cur.get("is_end"):
                break
            cursor = cur.get("next") or 0
            if not cursor:
                break
            time.sleep(0.4)
        collected.sort(key=lambda x: -x["like"])
        if total == 0 and collected:
            total = len(collected)
        return {"total": total, "items": collected[:50], "pinned": pinned[:5]}
