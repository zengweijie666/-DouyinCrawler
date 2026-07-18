# -*- coding: utf-8 -*-
# 文件名: _common.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: routers 共用工具(视频文件存在性批量检查 / VideoBrief 构造 / 路径工具)
"""
多个 router(creators / videos / favorites / stats)都需要:
- 判断 data/media/{aweme_id}/video.mp4 是否存在(has_video 字段)
- 从 db Row 构造 VideoBrief(填 has_script/has_video/is_favorite)

为避免 167 次 os.path.exists 系统调用, 提供批量扫描函数: 一次列出 media 目录,
用集合做 O(1) 存在性判断。
"""
import os
import re
import sys
from typing import Iterable, Set

from fastapi import HTTPException

from backend.schemas import VideoBrief

# 将项目根目录加入 sys.path, 保证 `from config import ...` 可导入
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from config import base_config  # noqa: E402


def get_media_dir() -> str:
    """返回媒体文件根目录(SAVE_DATA_PATH/media)。
    Returns:
        str: 绝对或相对路径, 取自 config.SAVE_DATA_PATH
    """
    return os.path.join(base_config.SAVE_DATA_PATH, "media")


def get_video_path(aweme_id: str) -> str:
    """返回单个视频文件的完整路径。
    Args:
        aweme_id: 视频 ID
    Returns:
        str: {SAVE_DATA_PATH}/media/{aweme_id}/video.mp4
    """
    return os.path.join(get_media_dir(), aweme_id, "video.mp4")


def scan_existing_video_aweme_ids(aweme_ids: Iterable[str]) -> Set[str]:
    """批量判断哪些 aweme_id 在本地已有 video.mp4。
    Args:
        aweme_ids: 待检查的 aweme_id 可迭代对象
    Returns:
        Set[str]: 存在视频文件的 aweme_id 集合
    核心逻辑:
        - 优先用 os.listdir(media_dir) 列出所有子目录, 与传入集合取交集(O(n+m))
        - 再对交集内的 aweme_id 调用 os.path.exists 精确判断 video.mp4 存在
        - 兼容 media 目录不存在的情况(返回空集)
    """
    media_dir = get_media_dir()
    result: Set[str] = set()
    if not os.path.isdir(media_dir):
        return result
    try:
        existing_dirs = set(os.listdir(media_dir))
    except OSError:
        return result
    # 只对既在 aweme_ids 又在磁盘上的候选做精确检查
    candidates = set(aweme_ids) & existing_dirs
    for aweme_id in candidates:
        if os.path.exists(os.path.join(media_dir, aweme_id, "video.mp4")):
            result.add(aweme_id)
    return result


def row_to_video_brief(row, has_video_set: Set[str]) -> VideoBrief:
    """从 db Row 构造 VideoBrief, 填充 has_script/has_video/is_favorite。
    Args:
        row: aiosqlite.Row, 至少含字段:
             aweme_id / title / cover_url / creator_hash / nickname /
             liked_count / create_time / has_script / is_favorite
             (has_script 与 is_favorite 由 SQL LEFT JOIN 子查询/字段提供)
        has_video_set: 已扫描出的本地存在视频的 aweme_id 集合
    Returns:
        VideoBrief
    核心逻辑:
        - has_video 由 aweme_id 是否在 has_video_set 中判断
        - has_script/is_favorite 由 SQL 端 LEFT JOIN 产生的 0/1 字段转 bool
    """
    aweme_id = row["aweme_id"]
    # 兼容 LEFT JOIN 用 0/1 整数表示的标志位
    has_script = bool(row["has_script"]) if "has_script" in row.keys() else False
    is_favorite = bool(row["is_favorite"]) if "is_favorite" in row.keys() else False
    return VideoBrief(
        aweme_id=aweme_id,
        title=row["title"] or "",
        cover_url=row["cover_url"] or "",
        creator_hash=row["creator_hash"] or "",
        nickname=row["nickname"] or "",
        liked_count=row["liked_count"] or "0",
        create_time=row["create_time"] or 0,
        has_script=has_script,
        has_video=aweme_id in has_video_set,
        is_favorite=is_favorite,
    )


# aweme_id 合法格式: 纯数字 6-25 位(抖音 aweme_id 均为纯数字)
_AWEME_ID_PATTERN = re.compile(r"^\d{6,25}$")


def validate_aweme_id(aweme_id: str) -> None:
    """校验 aweme_id 路径参数格式,防路径穿越。
    Args:
        aweme_id: 视频 ID 路径参数
    Raises:
        HTTPException(400): aweme_id 格式非法(非纯数字或长度不符)
    核心逻辑: 用正则 ^\d{6,25}$ 校验, 拒绝 ../../etc/passwd 等路径穿越尝试。
    """
    if not _AWEME_ID_PATTERN.match(aweme_id):
        raise HTTPException(status_code=400, detail="aweme_id 格式非法")
