# -*- coding: utf-8 -*-
# 文件名: help.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音签名(a_bogus)与 URL 解析工具
import random
import re
from typing import Optional

import execjs
from playwright.async_api import Page

from .models import VideoUrlInfo, CreatorUrlInfo
from tools.crawler_util import extract_url_params_to_dict

douyin_sign_obj = execjs.compile(open('libs/douyin.js', encoding='utf-8-sig').read())


def get_web_id():
    """生成随机 webid。
    Returns:
        19 位随机 webid 字符串
    """

    def e(t):
        if t is not None:
            return str(t ^ (int(16 * random.random()) >> (t // 4)))
        else:
            return ''.join(
                [str(int(1e7)), '-', str(int(1e3)), '-', str(int(4e3)), '-', str(int(8e3)), '-', str(int(1e11))]
            )

    web_id = ''.join(
        e(int(x)) if x in '018' else x for x in e(None)
    )
    return web_id.replace('-', '')[:19]


async def get_a_bogus(url: str, params: str, post_data: dict, user_agent: str, page: Page = None):
    """获取 a_bogus 参数。
    Args:
        url: 请求 URL
        params: 查询参数字符串
        post_data: POST 数据
        user_agent: 用户代理
        page: playwright Page(未使用)
    Returns:
        a_bogus 签名
    """
    return get_a_bogus_from_js(url, params, user_agent)


def get_a_bogus_from_js(url: str, params: str, user_agent: str):
    """通过 JS 获取 a_bogus 参数。
    Args:
        url: 请求 URL
        params: 查询参数字符串
        user_agent: 用户代理
    Returns:
        a_bogus 签名
    """
    sign_js_name = "sign_datail"
    if "/reply" in url:
        sign_js_name = "sign_reply"
    return douyin_sign_obj.call(sign_js_name, params, user_agent)


async def get_a_bogus_from_playwright(params: str, post_data: dict, user_agent: str, page: Page):
    """通过 playwright 获取 a_bogus(已弃用)。
    Args:
        params: 查询参数字符串
        post_data: POST 数据
        user_agent: 用户代理
        page: playwright Page
    Returns:
        a_bogus 签名
    """
    if not post_data:
        post_data = ""
    a_bogus = await page.evaluate(
        "([params, post_data, ua]) => window.bdms.init._v[2].p[42].apply(null, [0, 1, 8, params, post_data, ua])",
        [params, post_data, user_agent])
    return a_bogus


def parse_video_info_from_url(url: str) -> VideoUrlInfo:
    """从抖音视频 URL 解析视频 ID。
    支持格式:
        1. 普通视频链接: https://www.douyin.com/video/7525082444551310602
        2. modal_id 参数链接: https://www.douyin.com/user/xxx?modal_id=7525082444551310602
        3. 短链接: https://v.douyin.com/iF12345ABC/ (需客户端解析)
        4. 纯 ID: 7525082444551310602
    Args:
        url: 抖音视频链接或 ID
    Returns:
        VideoUrlInfo
    """
    if url.isdigit():
        return VideoUrlInfo(aweme_id=url, url_type="normal")

    if "v.douyin.com" in url or url.startswith("http") and len(url) < 50 and "video" not in url:
        return VideoUrlInfo(aweme_id="", url_type="short")

    params = extract_url_params_to_dict(url)
    modal_id = params.get("modal_id")
    if modal_id:
        return VideoUrlInfo(aweme_id=modal_id, url_type="modal")

    video_pattern = r'/video/(\d+)'
    match = re.search(video_pattern, url)
    if match:
        aweme_id = match.group(1)
        return VideoUrlInfo(aweme_id=aweme_id, url_type="normal")

    raise ValueError(f"Unable to parse video ID from URL: {url}")


def parse_creator_info_from_url(url: str) -> CreatorUrlInfo:
    """从抖音创作者主页 URL 解析创作者 ID。
    支持格式:
        1. 创作者主页: https://www.douyin.com/user/MS4wLjABAAAAxxx?from_tab_name=main
        2. 纯 ID: MS4wLjABAAAAxxx
    Args:
        url: 抖音创作者主页链接或 sec_user_id
    Returns:
        CreatorUrlInfo
    """
    if url.startswith("MS4wLjABAAAA") or (not url.startswith("http") and "douyin.com" not in url):
        return CreatorUrlInfo(sec_user_id=url)

    user_pattern = r'/user/([^/?]+)'
    match = re.search(user_pattern, url)
    if match:
        sec_user_id = match.group(1)
        return CreatorUrlInfo(sec_user_id=sec_user_id)

    raise ValueError(f"Unable to parse creator ID from URL: {url}")
