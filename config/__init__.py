# -*- coding: utf-8 -*-
# 文件名: __init__.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 配置模块入口,从 .env 加载配置并暴露为模块属性
import os
from dotenv import load_dotenv

# 加载 .env
load_dotenv()


def _get_bool(key: str, default: bool = False) -> bool:
    """从环境变量读取布尔值。
    Args:
        key: 环境变量名
        default: 默认值
    Returns:
        布尔值
    """
    val = os.getenv(key, str(default)).lower()
    return val in ("1", "true", "yes", "y", "on")


def _get_int(key: str, default: int = 0) -> int:
    """从环境变量读取整数。
    Args:
        key: 环境变量名
        default: 默认值
    Returns:
        整数
    """
    try:
        return int(os.getenv(key, str(default)))
    except (TypeError, ValueError):
        return default


def _get_str(key: str, default: str = "") -> str:
    """从环境变量读取字符串。
    Args:
        key: 环境变量名
        default: 默认值
    Returns:
        字符串
    """
    return os.getenv(key, default)


def _get_list(key: str, default: list = None) -> list:
    """从环境变量读取逗号分隔列表。空则返回 default。
    Args:
        key: 环境变量名
        default: 默认值
    Returns:
        字符串列表
    """
    val = os.getenv(key, "")
    if not val.strip():
        return default or []
    return [item.strip() for item in val.split(",") if item.strip()]


# 从 base_config 和 dy_config 导入所有配置项
from .base_config import *  # noqa: F401,F403
from .dy_config import *  # noqa: F401,F403
