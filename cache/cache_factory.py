# -*- coding: utf-8 -*-
# 文件名: cache_factory.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 缓存工厂,只支持本地内存缓存


class CacheFactory:
    """缓存工厂类。"""

    @staticmethod
    def create_cache(cache_type: str, *args, **kwargs):
        """创建缓存对象。
        Args:
            cache_type: 缓存类型,仅支持 'memory'
        Returns:
            ExpiringLocalCache 实例
        """
        if cache_type == 'memory':
            from .local_cache import ExpiringLocalCache
            return ExpiringLocalCache(*args, **kwargs)
        raise ValueError(f'Unknown cache type: {cache_type}')
