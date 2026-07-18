# -*- coding: utf-8 -*-
# 文件名: stats.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 统计路由(概览仪表盘 / 最近视频 / 视频时长扫描)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /stats               概览统计(博主数/视频数/总字数/视频时长/近7天新增)
- GET /stats/recent-videos 最近视频(limit, create_time DESC)
"""
import asyncio
import os
import re
import shutil
import subprocess
import time
from typing import List, Optional

from fastapi import APIRouter, Query

from backend.db import get_db
from backend.routers._common import get_media_dir, row_to_video_brief, scan_existing_video_aweme_ids
from backend.schemas import Stats, VideoBrief

router = APIRouter()

# ===== 视频时长缓存(进程生命周期内有效) =====
# 首次请求 /stats 时扫描 data/media/{aweme_id}/video.mp4 用 ffmpeg 解析时长
# 后续请求直接读缓存, 避免重复扫描
_video_seconds_cache: Optional[int] = None
_video_seconds_lock = asyncio.Lock()


def _find_ffmpeg_binary() -> Optional[str]:
    """查找 ffmpeg 可执行文件路径。
    Returns:
        ffmpeg 路径字符串; 未找到返回 None
    核心逻辑:
        1. 优先查 PATH 中的 ffmpeg;
        2. 回退到 imageio-ffmpeg 包提供的二进制。
    """
    path = shutil.which("ffmpeg")
    if path:
        return path
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


# 匹配 ffmpeg stderr 输出中的 "Duration: HH:MM:SS.xx"
_DURATION_PATTERN = re.compile(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)")


def _probe_video_duration(ffmpeg_bin: str, video_path: str) -> float:
    """用 ffmpeg -i 从 stderr 解析视频时长(秒)。
    Args:
        ffmpeg_bin: ffmpeg 可执行文件路径
        video_path: 视频文件路径
    Returns:
        视频时长(秒); 失败返回 0.0
    核心逻辑:
        - ffmpeg 不带输出参数会以非零码退出, 但 stderr 含 "Duration: ..." 信息
        - 用正则提取 HH:MM:SS.xx 转换为秒
        - 单文件超时 3s, 失败不影响整体扫描
    """
    try:
        result = subprocess.run(
            [ffmpeg_bin, "-i", video_path],
            capture_output=True,
            text=True,
            timeout=3,
        )
        # ffmpeg 无输出参数会退出码 1, 但 stderr 有 metadata
        match = _DURATION_PATTERN.search(result.stderr or "")
        if match:
            h, m, s = match.groups()
            return int(h) * 3600 + int(m) * 60 + float(s)
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return 0.0


def _scan_total_video_seconds_sync() -> int:
    """同步扫描所有本地视频文件, 累加时长。
    Returns:
        总时长(秒, 整数)
    核心逻辑:
        - 遍历 data/media/{aweme_id}/video.mp4
        - 用 ffmpeg 解析每个视频时长
        - 单个失败跳过(返回 0.0)
        - 找不到 ffmpeg 时返回 0
    """
    ffmpeg_bin = _find_ffmpeg_binary()
    if not ffmpeg_bin:
        return 0
    media_dir = get_media_dir()
    if not os.path.isdir(media_dir):
        return 0
    total = 0.0
    try:
        for aweme_id in os.listdir(media_dir):
            video_path = os.path.join(media_dir, aweme_id, "video.mp4")
            if os.path.isfile(video_path):
                total += _probe_video_duration(ffmpeg_bin, video_path)
    except OSError:
        pass
    return int(total)


async def _get_total_video_seconds() -> int:
    """获取所有本地视频的总时长(秒), 带缓存。
    Returns:
        总时长(秒)
    核心逻辑:
        - 首次调用扫描 data/media 用 ffmpeg 解析, 缓存结果
        - 后续调用直接返回缓存值
        - 用 asyncio.Lock 避免并发首次扫描
        - 扫描在线程池执行避免阻塞事件循环
    """
    global _video_seconds_cache
    if _video_seconds_cache is not None:
        return _video_seconds_cache
    async with _video_seconds_lock:
        # 双重检查: 等锁期间可能已被其他请求填充
        if _video_seconds_cache is not None:
            return _video_seconds_cache
        total = await asyncio.to_thread(_scan_total_video_seconds_sync)
        _video_seconds_cache = total
        return total


@router.get("/stats", response_model=Stats)
async def get_stats():
    """全局概览统计(首页仪表盘)。
    Returns:
        Stats
    核心逻辑:
        - creator_count: SELECT COUNT(*) FROM creator
        - video_count: SELECT COUNT(*) FROM aweme
        - total_script_chars: SELECT COALESCE(SUM(char_count), 0) FROM script
        - total_video_seconds: 扫描 data/media 用 ffmpeg 解析(带缓存)
        - recent_7d_count: aweme.last_modify_ts > 7天前时间戳
    """
    db = await get_db()

    cur_creator = await db.execute("SELECT COUNT(*) AS c FROM creator")
    creator_count = (await cur_creator.fetchone())["c"]

    cur_video = await db.execute("SELECT COUNT(*) AS c FROM aweme")
    video_count = (await cur_video.fetchone())["c"]

    cur_chars = await db.execute("SELECT COALESCE(SUM(char_count), 0) AS c FROM script")
    total_script_chars = (await cur_chars.fetchone())["c"]

    # 7 天前时间戳(秒)
    seven_days_ago = int(time.time()) - 7 * 24 * 3600
    cur_recent = await db.execute(
        "SELECT COUNT(*) AS c FROM aweme WHERE last_modify_ts > ?", (seven_days_ago,)
    )
    recent_7d_count = (await cur_recent.fetchone())["c"]

    # 扫描本地视频总时长(带缓存, 首次较慢后续秒回)
    total_video_seconds = await _get_total_video_seconds()

    return Stats(
        creator_count=creator_count,
        video_count=video_count,
        total_script_chars=total_script_chars,
        total_video_seconds=total_video_seconds,
        recent_7d_count=recent_7d_count,
    )


@router.get("/stats/recent-videos", response_model=List[VideoBrief])
async def recent_videos(
    limit: int = Query(10, ge=1, le=100, description="返回条数"),
):
    """最近视频, 按 create_time DESC。
    Args:
        limit: 返回条数(默认 10)
    Returns:
        List[VideoBrief]
    核心逻辑:
        - LEFT JOIN script/favorite 取标志位
        - has_video 批量扫描
    """
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
               a.liked_count, a.create_time,
               CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
               CASE WHEN f.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS is_favorite
        FROM aweme a
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
        ORDER BY a.create_time DESC
        LIMIT ?
        """,
        (limit,),
    )
    rows = await cursor.fetchall()
    aweme_ids = [r["aweme_id"] for r in rows]
    has_video_set = scan_existing_video_aweme_ids(aweme_ids)
    return [row_to_video_brief(r, has_video_set) for r in rows]
