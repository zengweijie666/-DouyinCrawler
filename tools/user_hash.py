# -*- coding: utf-8 -*-
# 文件名: user_hash.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 用户 ID 匿名化与昵称脱敏工具
import hashlib


def anonymize_user_id(user_id) -> str:
    """把原始用户 ID 转成匿名哈希,用于内容/评论记录的创作者分组。
    Args:
        user_id: 原始用户 ID
    Returns:
        sha256 截断 16 位的十六进制串
    """
    if user_id is None:
        return ""
    s = str(user_id).strip()
    if not s:
        return ""
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:16]


def mask_nickname(name) -> str:
    """昵称中间脱敏:首尾各保留 1 字,中间替换为星号。
    Args:
        name: 原始昵称
    Returns:
        脱敏后的昵称
    """
    if name is None:
        return ""
    s = str(name)
    if len(s) <= 1:
        return "*"
    if len(s) == 2:
        return s[0] + "*"
    return s[0] + "***" + s[-1]
