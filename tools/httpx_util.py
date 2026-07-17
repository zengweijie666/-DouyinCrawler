# -*- coding: utf-8 -*-
# 文件名: httpx_util.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: httpx 客户端工具
import httpx
import config


def make_async_client(**kwargs) -> httpx.AsyncClient:
    """创建统一配置的 httpx.AsyncClient。
    Args:
        **kwargs: 传给 AsyncClient 的参数
    Returns:
        httpx.AsyncClient
    """
    kwargs.setdefault("verify", not getattr(config, "DISABLE_SSL_VERIFY", False))
    return httpx.AsyncClient(**kwargs)
