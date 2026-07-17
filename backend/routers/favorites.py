# -*- coding: utf-8 -*-
# 文件名: favorites.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 收藏路由(列表 / 添加 / 取消)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET    /favorites               收藏列表(分页, JOIN aweme)
- POST   /favorites/{aweme_id}    添加收藏(INSERT OR REPLACE)
- DELETE /favorites/{aweme_id}    取消收藏(DELETE)
"""
import time
from typing import List

from fastapi import APIRouter, Query

from backend.db import db_lock, get_db
from backend.routers._common import row_to_video_brief, scan_existing_video_aweme_ids
from backend.schemas import PaginatedResponse, VideoBrief

router = APIRouter()


@router.get("/favorites", response_model=PaginatedResponse[VideoBrief])
async def list_favorites(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
):
    """收藏列表(分页), 按收藏时间倒序。
    Args:
        page: 页码
        page_size: 每页条数
    Returns:
        PaginatedResponse[VideoBrief]
    核心逻辑:
        - INNER JOIN favorite + aweme(只返回已收藏的视频)
        - LEFT JOIN script 判断 has_script
        - has_video 批量扫描
        - 按 favorite.created_ts DESC 排序
    """
    db = await get_db()
    offset = (page - 1) * page_size
    cursor = await db.execute(
        """
        SELECT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
               a.liked_count, a.create_time,
               CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
               1 AS is_favorite
        FROM favorite f
        INNER JOIN aweme a ON a.aweme_id = f.aweme_id
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        ORDER BY f.created_ts DESC
        LIMIT ? OFFSET ?
        """,
        (page_size, offset),
    )
    rows = await cursor.fetchall()
    aweme_ids = [r["aweme_id"] for r in rows]
    has_video_set = scan_existing_video_aweme_ids(aweme_ids)
    items: List[VideoBrief] = [row_to_video_brief(r, has_video_set) for r in rows]

    cur_total = await db.execute("SELECT COUNT(*) AS c FROM favorite")
    row_total = await cur_total.fetchone()
    total = row_total["c"] if row_total else 0
    return PaginatedResponse[VideoBrief](items=items, total=total, page=page, page_size=page_size)


@router.post("/favorites/{aweme_id}")
async def add_favorite(aweme_id: str):
    """添加收藏。
    Args:
        aweme_id: 视频 ID
    Returns:
        dict: {"ok": true, "is_favorite": true}
    核心逻辑: INSERT OR REPLACE, created_ts 用当前时间戳。
    """
    db = await get_db()
    async with db_lock():
        await db.execute(
            "INSERT OR REPLACE INTO favorite(aweme_id, created_ts) VALUES(?, ?)",
            (aweme_id, int(time.time())),
        )
        await db.commit()
    return {"ok": True, "is_favorite": True}


@router.delete("/favorites/{aweme_id}")
async def remove_favorite(aweme_id: str):
    """取消收藏。
    Args:
        aweme_id: 视频 ID
    Returns:
        dict: {"ok": true, "is_favorite": false}
    核心逻辑: DELETE, 即使未收藏也返回成功(幂等)。
    """
    db = await get_db()
    async with db_lock():
        await db.execute("DELETE FROM favorite WHERE aweme_id = ?", (aweme_id,))
        await db.commit()
    return {"ok": True, "is_favorite": False}
