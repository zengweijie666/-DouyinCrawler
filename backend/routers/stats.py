# -*- coding: utf-8 -*-
# 文件名: stats.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 统计路由(概览仪表盘 / 最近视频)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /stats               概览统计(博主数/视频数/总字数/近7天新增)
- GET /stats/recent-videos 最近视频(limit, create_time DESC)
"""
import time
from typing import List

from fastapi import APIRouter, Query

from backend.db import get_db
from backend.routers._common import row_to_video_brief, scan_existing_video_aweme_ids
from backend.schemas import Stats, VideoBrief

router = APIRouter()


@router.get("/stats", response_model=Stats)
async def get_stats():
    """全局概览统计(首页仪表盘)。
    Returns:
        Stats
    核心逻辑:
        - creator_count: SELECT COUNT(*) FROM creator
        - video_count: SELECT COUNT(*) FROM aweme
        - total_script_chars: SELECT COALESCE(SUM(char_count), 0) FROM script
        - total_video_seconds: 暂返回 0(无时长元数据)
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

    return Stats(
        creator_count=creator_count,
        video_count=video_count,
        total_script_chars=total_script_chars,
        total_video_seconds=0,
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
