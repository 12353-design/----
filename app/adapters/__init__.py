"""适配器注册表。新增平台只需在 ADAPTERS 里加一行。"""
from __future__ import annotations

from .base import Adapter
from .bilibili import BilibiliAdapter
from .douyin import DouyinAdapter

ADAPTERS: list[Adapter] = [BilibiliAdapter(), DouyinAdapter()]


def pick(url: str, title: str, exe: str) -> Adapter | None:
    """按注册顺序返回第一个匹配的适配器（已禁用的跳过）。"""
    for a in ADAPTERS:
        if getattr(a, "enabled", True) is False:
            continue
        try:
            if a.match(url, title, exe):
                return a
        except Exception:
            continue
    return None


def by_name(name: str) -> Adapter | None:
    for a in ADAPTERS:
        if a.name == name:
            return a
    return None
