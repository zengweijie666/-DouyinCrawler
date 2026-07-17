# -*- coding: utf-8 -*-
# 文件名: abs_cache.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 缓存抽象基类
from abc import ABC, abstractmethod
from typing import Any, List, Optional


class AbstractCache(ABC):
    """缓存抽象基类。"""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值。
        Args:
            key: 缓存键
        Returns:
            缓存值,不存在返回 None
        """
        raise NotImplementedError

    @abstractmethod
    def set(self, key: str, value: Any, expire_time: int) -> None:
        """设置缓存值。
        Args:
            key: 缓存键
            value: 缓存值
            expire_time: 过期时间(秒)
        """
        raise NotImplementedError

    @abstractmethod
    def keys(self, pattern: str) -> List[str]:
        """获取匹配模式的所有键。
        Args:
            pattern: 匹配模式
        Returns:
            匹配的键列表
        """
        raise NotImplementedError
