# -*- coding: utf-8 -*-
# 文件名: base_crawler.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 爬虫/登录/存储/API 客户端抽象基类
from abc import ABC, abstractmethod
from typing import Dict, Optional

from playwright.async_api import BrowserContext, BrowserType, Playwright


class AbstractCrawler(ABC):
    """爬虫抽象基类。"""

    @abstractmethod
    async def start(self):
        """启动爬虫。"""
        pass

    @abstractmethod
    async def search(self):
        """搜索模式。"""
        pass

    @abstractmethod
    async def launch_browser(self, chromium: BrowserType, playwright_proxy: Optional[Dict], user_agent: Optional[str], headless: bool = True) -> BrowserContext:
        """启动浏览器。
        Args:
            chromium: chromium 浏览器类型
            playwright_proxy: playwright 代理配置
            user_agent: 用户代理
            headless: 是否无头模式
        Returns:
            BrowserContext
        """
        pass

    async def launch_browser_with_cdp(self, playwright: Playwright, playwright_proxy: Optional[Dict], user_agent: Optional[str], headless: bool = True) -> BrowserContext:
        """CDP 模式启动浏览器(可选实现,默认回退到标准模式)。
        Args:
            playwright: playwright 实例
            playwright_proxy: 代理配置
            user_agent: 用户代理
            headless: 无头模式
        Returns:
            BrowserContext
        """
        return await self.launch_browser(playwright.chromium, playwright_proxy, user_agent, headless)


class AbstractLogin(ABC):
    """登录抽象基类。"""

    @abstractmethod
    async def begin(self):
        """开始登录。"""
        pass

    @abstractmethod
    async def login_by_qrcode(self):
        """扫码登录。"""
        pass

    @abstractmethod
    async def login_by_mobile(self):
        """手机号登录。"""
        pass

    @abstractmethod
    async def login_by_cookies(self):
        """Cookie 登录。"""
        pass


class AbstractStore(ABC):
    """存储抽象基类。"""

    @abstractmethod
    async def store_content(self, content_item: Dict):
        """存储内容。"""
        pass

    @abstractmethod
    async def store_comment(self, comment_item: Dict):
        """存储评论。"""
        pass

    @abstractmethod
    async def store_creator(self, creator: Dict):
        """存储创作者。"""
        pass


class AbstractStoreImage(ABC):
    """图片存储抽象基类。"""

    async def store_image(self, image_content_item: Dict):
        """存储图片。"""
        pass


class AbstractStoreVideo(ABC):
    """视频存储抽象基类。"""

    async def store_video(self, video_content_item: Dict):
        """存储视频。"""
        pass


class AbstractApiClient(ABC):
    """API 客户端抽象基类。"""

    @abstractmethod
    async def request(self, method, url, **kwargs):
        """发起请求。"""
        pass

    @abstractmethod
    async def update_cookies(self, browser_context: BrowserContext):
        """更新 cookies。"""
        pass
