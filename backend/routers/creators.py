# -*- coding: utf-8 -*-
# 文件名: creators.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 博主相关路由(列表/详情/博主下视频)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /creators                    博主分页列表(video_count DESC)
- GET /creators/{creator_hash}     博主详情
- GET /creators/{creator_hash}/videos  博主下视频列表(分页, 含 has_script/has_video/is_favorite)
"""
from typing import List

from fastapi import APIRouter, HTTPException, Query

from backend.db import get_db
from backend.routers._common import row_to_video_brief, scan_existing_video_aweme_ids
from backend.schemas import Creator, PaginatedResponse, VideoBrief

router = APIRouter()


@router.get("/creators", response_model=PaginatedResponse[Creator])
async def list_creators(
    page: int = Query(1, ge=1, description="页码(从1开始)"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
):
    """博主分页列表, 按 video_count 降序。
    Args:
        page: 页码(1-based)
        page_size: 每页条数
    Returns:
        PaginatedResponse[Creator]
    核心逻辑:
        - SELECT * FROM creator ORDER BY video_count DESC LIMIT ? OFFSET ?
        - total 用单独 COUNT 查询
    """
    db = await get_db()
    offset = (page - 1) * page_size
    # 查当前页
    cursor = await db.execute(
        "SELECT * FROM creator ORDER BY video_count DESC LIMIT ? OFFSET ?",
        (page_size, offset),
    )
    rows = await cursor.fetchall()
    items = [Creator(**dict(r)) for r in rows]
    # 查总数
    cur_total = await db.execute("SELECT COUNT(*) AS c FROM creator")
    row_total = await cur_total.fetchone()
    total = row_total["c"] if row_total else 0
    return PaginatedResponse[Creator](items=items, total=total, page=page, page_size=page_size)


@router.get("/creators/{creator_hash}", response_model=Creator)
async def get_creator(creator_hash: str):
    """博主详情。
    Args:
        creator_hash: 博主哈希
    Returns:
        Creator
    Raises:
        HTTPException 404: 博主不存在
    """
    db = await get_db()
    cursor = await db.execute(
        "SELECT * FROM creator WHERE creator_hash = ?", (creator_hash,)
    )
    row = await cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="博主不存在")
    return Creator(**dict(row))


@router.get("/creators/{creator_hash}/videos", response_model=PaginatedResponse[VideoBrief])
async def list_creator_videos(
    creator_hash: str,
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
):
    """指定博主的视频列表(分页), 含 has_script/has_video/is_favorite。
    Args:
        creator_hash: 博主哈希
        page: 页码
        page_size: 每页条数
    Returns:
        PaginatedResponse[VideoBrief]
    核心逻辑:
        - LEFT JOIN favorite 判断 is_favorite
        - LEFT JOIN script 判断 has_script
        - has_video 通过扫描本地 media 目录批量判断
    """
    db = await get_db()
    offset = (page - 1) * page_size
    # 当前页视频(带 has_script / is_favorite 标志位)
    cursor = await db.execute(
        """
        SELECT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
               a.liked_count, a.create_time,
               CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
               CASE WHEN f.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS is_favorite
        FROM aweme a
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
        WHERE a.creator_hash = ?
        ORDER BY a.create_time DESC
        LIMIT ? OFFSET ?
        """,
        (creator_hash, page_size, offset),
    )
    rows = await cursor.fetchall()
    # 批量扫描本地视频文件
    aweme_ids = [r["aweme_id"] for r in rows]
    has_video_set = scan_existing_video_aweme_ids(aweme_ids)
    items: List[VideoBrief] = [row_to_video_brief(r, has_video_set) for r in rows]
    # 总数
    cur_total = await db.execute(
        "SELECT COUNT(*) AS c FROM aweme WHERE creator_hash = ?", (creator_hash,)
    )
    row_total = await cur_total.fetchone()
    total = row_total["c"] if row_total else 0
    return PaginatedResponse[VideoBrief](items=items, total=total, page=page, page_size=page_size)
