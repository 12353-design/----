"""抖音适配器（占位）。

当前不启用，仅预留结构与接入点：一旦接入，patrol.py 无需改动即可支持抖音。
真实实现需要解决三件事（按难度排序）：
  1. 内容识别：网页版 URL 形如 https://www.douyin.com/video/<19位id>，可从地址栏直读；
  2. 文本来源：抖音无字幕接口，需 WASAPI loopback 录制系统声音 → 语音转写（ASR）；
  3. 评论获取：接口需 a_bogus 签名，易随官方改版失效，可降级为不取评论。
"""
from __future__ import annotations

import re

from .base import Adapter

_URL_ID_RE = re.compile(r"douyin\.com/video/(\d{15,25})")


class DouyinAdapter(Adapter):
    name = "douyin"
    url_patterns = ("douyin.com",)
    enabled = False

    def match(self, url: str, title: str, exe: str) -> bool:
        u = (url or "").lower()
        if "douyin.com" in u:
            return True
        # 桌面客户端标题通常带有「抖音」
        return "抖音" in (title or "") and "douyin" in (exe or "").lower()

    def parse_id(self, url: str, title: str) -> str | None:
        m = _URL_ID_RE.search(url or "")
        return m.group(1) if m else None

    def watch_url(self, content_id: str) -> str:
        return f"https://www.douyin.com/video/{content_id}"

    def fetch(self, content_id: str) -> dict:
        raise NotImplementedError(
            "抖音适配器尚未启用：需要先接入系统音频录制 + 语音转写链路（见模块注释）。"
        )
