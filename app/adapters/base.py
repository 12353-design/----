"""平台适配器基类。

新增平台只需实现一个 Adapter 子类：
  - name:           平台标识
  - match():        判断当前窗口/URL 是否属于本平台
  - parse_id():     从 URL 或窗口标题中解析出内容 ID
  - fetch():        抓取字幕/文本、弹幕、评论，返回统一结构的 dict
抖音适配器见 douyin.py（当前为占位实现）。
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class Adapter(ABC):
    name = "base"
    #: 用于判断窗口是否属于本平台的正则（对窗口标题/URL 匹配）
    url_patterns: tuple[str, ...] = ()

    @abstractmethod
    def match(self, url: str, title: str, exe: str) -> bool:
        """当前前台窗口是否正在播放本平台的内容。"""

    @abstractmethod
    def parse_id(self, url: str, title: str) -> str | None:
        """解析内容 ID（B 站为 BV 号），失败返回 None。"""

    @abstractmethod
    def fetch(self, content_id: str) -> dict:
        """抓取完整原始数据，结构见 collect.normalize 注释。"""

    # 可选：把解析出的 ID 还原成可访问链接
    def watch_url(self, content_id: str) -> str:
        return ""
