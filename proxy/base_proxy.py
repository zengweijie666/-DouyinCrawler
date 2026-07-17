# -*- coding: utf-8 -*-
# @File    : base_proxy.py
# @Time    : 2026-07-17
# @Author  : relakkes@gmail.com (原作) / DouyinCrawler2Script 适配
# @Desc    : 代理 IP 提供者抽象基类与 IP 缓存管理。本项目仅使用内存缓存（移除 Redis 依赖）。
# @Source  : 改造自 MediaCrawler 项目（https://github.com/NanmiCoder/MediaCrawler）
# @License : NON-COMMERCIAL LEARNING LICENSE 1.1
#
# 声明：本代码仅供学习和研究目的使用。使用者应遵守以下原则：
# 1. 不得用于任何商业用途。
# 2. 使用时应遵守目标平台的使用条款和 robots.txt 规则。
# 3. 不得进行大规模爬取或对平台造成运营干扰。
# 4. 应合理控制请求频率，避免给目标平台带来不必要的负担。
# 5. 不得用于任何非法或不当的用途。
# 使用本代码即表示您同意遵守上述条款。

import json
from abc import ABC, abstractmethod
from typing import List

import config
from cache.abs_cache import AbstractCache
from cache.cache_factory import CacheFactory
from tools import utils

from .types import IpInfoModel


class IpGetError(Exception):
    """ ip get error"""


class ProxyProvider(ABC):
    @abstractmethod
    async def get_proxy(self, num: int) -> List[IpInfoModel]:
        """
        Abstract method to get IP, different HTTP proxy providers need to implement this method
        :param num: Number of IPs to extract
        :return:
        """
        raise NotImplementedError



class IpCache:
    """IP 缓存管理：本项目仅使用内存缓存（不再依赖 Redis）。

    出参：
        - set_ip / load_all_ip 操作结果
    入参：
        - ip_key / ip_value_info / ex / proxy_brand_name 见方法签名
    核心逻辑：通过 CacheFactory 创建内存缓存实例，存储与读取代理 IP 列表。
    """

    def __init__(self):
        self.cache_client: AbstractCache = CacheFactory.create_cache(cache_type=config.CACHE_TYPE_MEMORY)

    def set_ip(self, ip_key: str, ip_value_info: str, ex: int) -> None:
        """
        设置 IP（带过期时间）。内存缓存会在过期后自动删除。
        :param ip_key: 缓存键
        :param ip_value_info: IP 信息 JSON 字符串
        :param ex: 过期时间（秒）
        """
        self.cache_client.set(key=ip_key, value=ip_value_info, expire_time=ex)

    def load_all_ip(self, proxy_brand_name: str) -> List[IpInfoModel]:
        """
        加载该代理品牌下所有未过期的 IP 信息。
        :param proxy_brand_name: 代理提供商标识
        :return: IpInfoModel 列表
        """
        all_ip_list: List[IpInfoModel] = []
        all_ip_keys: List[str] = self.cache_client.keys(pattern=f"{proxy_brand_name}_*")
        try:
            for ip_key in all_ip_keys:
                ip_value = self.cache_client.get(ip_key)
                if not ip_value:
                    continue
                all_ip_list.append(IpInfoModel(**json.loads(ip_value)))
        except Exception as e:
            utils.logger.error("[IpCache.load_all_ip] 读取 IP 缓存失败", e)
        return all_ip_list
