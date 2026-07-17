# -*- coding: utf-8 -*-
# 文件名: exception.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音抓取异常定义
from httpx import RequestError


class DataFetchError(RequestError):
    """抓取数据时发生的错误。"""


class IPBlockError(RequestError):
    """IP 被封禁错误。"""
