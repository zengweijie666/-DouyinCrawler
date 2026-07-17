# -*- coding: utf-8 -*-
# 文件名: local_cache.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 本地内存缓存,支持过期清理
import asyncio
import time
from typing import Any, Dict, List, Optional, Tuple

from cache.abs_cache import AbstractCache


class ExpiringLocalCache(AbstractCache):
    """支持过期的本地内存缓存。"""

    def __init__(self, cron_interval: int = 10):
        """初始化本地缓存。
        Args:
            cron_interval: 定时清理间隔(秒)
        """
        self._cron_interval = cron_interval
        self._cache_container: Dict[str, Tuple[Any, float]] = {}
        self._cron_task: Optional[asyncio.Task] = None
        self._schedule_clear()

    def __del__(self):
        """析构函数,清理定时任务。"""
        if self._cron_task is not None:
            self._cron_task.cancel()

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值。"""
        value, expire_time = self._cache_container.get(key, (None, 0))
        if value is None:
            return None
        if expire_time < time.time():
            del self._cache_container[key]
            return None
        return value

    def set(self, key: str, value: Any, expire_time: int) -> None:
        """设置缓存值。"""
        self._cache_container[key] = (value, time.time() + expire_time)

    def keys(self, pattern: str) -> List[str]:
        """获取匹配模式的所有键。"""
        if pattern == '*':
            return list(self._cache_container.keys())
        if '*' in pattern:
            pattern = pattern.replace('*', '')
        return [key for key in self._cache_container.keys() if pattern in key]

    def _schedule_clear(self):
        """启动定时清理任务。"""
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        self._cron_task = loop.create_task(self._start_clear_cron())

    def _clear(self):
        """按过期时间清理缓存。"""
        for key, (value, expire_time) in list(self._cache_container.items()):
            if expire_time < time.time():
                del self._cache_container[key]

    async def _start_clear_cron(self):
        """定时清理协程。"""
        while True:
            self._clear()
            await asyncio.sleep(self._cron_interval)


class LocalCache(ExpiringLocalCache):
    """本地内存缓存的别名(向后兼容)。"""
    pass
