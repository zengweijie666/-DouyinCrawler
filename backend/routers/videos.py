# -*- coding: utf-8 -*-
# 文件名: videos.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 视频相关路由(列表筛选+排序 / 详情 / 视频流播放)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /videos                 视频列表(分页+筛选+排序)
- GET /videos/{aweme_id}      视频详情(含口播稿与分类)
- GET /videos/{aweme_id}/stream  视频流(支持 HTTP Range 请求, 206 Partial Content)

筛选: creator_hash / category_id / favorite / q(标题 LIKE)
排序: latest(create_time DESC) / popular(liked_count CAST INT DESC) / chars(script.char_count DESC)
"""
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response

from backend.db import get_db
from backend.routers._common import (
    get_video_path,
    row_to_video_brief,
    scan_existing_video_aweme_ids,
    validate_aweme_id,
)
from backend.schemas import PaginatedResponse, VideoBrief, VideoDetail

router = APIRouter()


def _build_where(
    creator_hash: Optional[str],
    category_id: Optional[int],
    favorite: Optional[bool],
    q: Optional[str],
):
    """构造 videos 列表的 WHERE 子句与参数。
    Args:
        creator_hash: 博主哈希(可选)
        category_id: 分类 ID(可选, 触发 JOIN aweme_category)
        favorite: 是否仅看收藏(可选)
        q: 标题模糊查询(可选)
    Returns:
        Tuple[str, list]: (where_sql, params)
    核心逻辑: 拼接 AND 条件, 参数用 ? 占位防注入。
    """
    clauses = []
    params = []
    if creator_hash:
        clauses.append("a.creator_hash = ?")
        params.append(creator_hash)
    if category_id is not None:
        clauses.append("ac.category_id = ?")
        params.append(category_id)
    if favorite:
        clauses.append("f.aweme_id IS NOT NULL")
    if q:
        clauses.append("a.title LIKE ?")
        params.append(f"%{q}%")
    where_sql = "WHERE " + " AND ".join(clauses) if clauses else ""
    return where_sql, params


@router.get("/videos", response_model=PaginatedResponse[VideoBrief])
async def list_videos(
    page: int = Query(1, ge=1, description="页码(1-based)"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    creator_hash: Optional[str] = Query(None, description="博主哈希筛选"),
    category_id: Optional[int] = Query(None, description="分类 ID 筛选"),
    favorite: Optional[bool] = Query(None, description="仅看收藏"),
    q: Optional[str] = Query(None, description="标题模糊搜索"),
    sort: str = Query("latest", description="排序: latest|popular|chars"),
):
    """视频列表, 支持分页 / 筛选 / 排序。
    Args:
        page: 页码
        page_size: 每页条数
        creator_hash: 博主哈希筛选
        category_id: 分类筛选(触发 JOIN aweme_category)
        favorite: true 时仅返回已收藏
        q: 标题模糊搜索
        sort: latest(create_time DESC) / popular(liked_count CAST INT DESC) / chars(script.char_count DESC)
    Returns:
        PaginatedResponse[VideoBrief]
    核心逻辑:
        - 按 sort 构造 ORDER BY
        - LEFT JOIN script/favorite/aweme_category 满足筛选与标志位
        - has_video 用批量扫描集合判断
    """
    db = await get_db()
    where_sql, params = _build_where(creator_hash, category_id, favorite, q)

    # 排序子句(白名单防注入)
    if sort == "popular":
        order_sql = "ORDER BY CAST(a.liked_count AS INTEGER) DESC"
    elif sort == "chars":
        order_sql = "ORDER BY s.char_count DESC"
    else:
        order_sql = "ORDER BY a.create_time DESC"

    # category_id 筛选需要 JOIN aweme_category; 否则不强制 JOIN(避免过滤掉未分类的)
    join_cat = "LEFT JOIN aweme_category ac ON ac.aweme_id = a.aweme_id" if category_id is not None else ""

    offset = (page - 1) * page_size
    sql = f"""
        SELECT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
               a.liked_count, a.create_time,
               CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
               CASE WHEN f.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS is_favorite
        FROM aweme a
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
        {join_cat}
        {where_sql}
        {order_sql}
        LIMIT ? OFFSET ?
    """
    # 注意: 当 category_id 筛选时, 可能因 JOIN 产生重复行(一个视频多个分类), 用 DISTINCT aweme_id 去重
    if category_id is not None:
        sql = f"""
            SELECT DISTINCT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
                   a.liked_count, a.create_time,
                   CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
                   CASE WHEN f.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS is_favorite
            FROM aweme a
            LEFT JOIN script s ON s.aweme_id = a.aweme_id
            LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
            INNER JOIN aweme_category ac ON ac.aweme_id = a.aweme_id
            {where_sql.replace("ac.category_id = ?", "ac.category_id = ?")}
            {order_sql}
            LIMIT ? OFFSET ?
        """
    cursor = await db.execute(sql, (*params, page_size, offset))
    rows = await cursor.fetchall()

    # 批量扫描本地视频文件
    aweme_ids = [r["aweme_id"] for r in rows]
    has_video_set = scan_existing_video_aweme_ids(aweme_ids)
    items: List[VideoBrief] = [row_to_video_brief(r, has_video_set) for r in rows]

    # 总数(用同样 WHERE 条件, 但不加 LIMIT/OFFSET; category_id 时用 INNER JOIN)
    if category_id is not None:
        count_sql = f"""
            SELECT COUNT(*) AS c FROM (
                SELECT DISTINCT a.aweme_id FROM aweme a
                INNER JOIN aweme_category ac ON ac.aweme_id = a.aweme_id
                LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
                {where_sql}
            )
        """
    else:
        count_sql = f"""
            SELECT COUNT(*) AS c FROM aweme a
            LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
            {where_sql}
        """
    cur_total = await db.execute(count_sql, params)
    row_total = await cur_total.fetchone()
    total = row_total["c"] if row_total else 0

    return PaginatedResponse[VideoBrief](items=items, total=total, page=page, page_size=page_size)


@router.get("/videos/{aweme_id}", response_model=VideoDetail)
async def get_video(aweme_id: str):
    """视频详情, 含口播稿全文与分类名称列表。
    Args:
        aweme_id: 视频 ID
    Returns:
        VideoDetail
    Raises:
        HTTPException 400: aweme_id 格式非法
        HTTPException 404: 视频不存在
    核心逻辑:
        - validate_aweme_id 校验路径参数
        - LEFT JOIN script 取 content
        - LEFT JOIN favorite 判断 is_favorite
        - 子查询聚合 categories 名称(GROUP_CONCAT)
        - has_video 单点检查(详情页只查一次)
    """
    validate_aweme_id(aweme_id)
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT a.aweme_id, a.title, a.cover_url, a.creator_hash, a.nickname,
               a.liked_count, a.create_time, a.`desc`, a.collected_count,
               a.comment_count, a.share_count, a.aweme_url,
               s.content AS script_content, s.char_count,
               CASE WHEN s.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS has_script,
               CASE WHEN f.aweme_id IS NOT NULL THEN 1 ELSE 0 END AS is_favorite,
               (SELECT GROUP_CONCAT(c.name, ',') FROM aweme_category ac
                JOIN category c ON c.id = ac.category_id
                WHERE ac.aweme_id = a.aweme_id) AS category_names
        FROM aweme a
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
        WHERE a.aweme_id = ?
        """,
        (aweme_id,),
    )
    row = await cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="视频不存在")

    # 拆分分类名称字符串为列表
    cat_names_str = row["category_names"] or ""
    categories = [name for name in cat_names_str.split(",") if name] if cat_names_str else []

    # 单点检查视频文件存在
    has_video = {aweme_id} if scan_existing_video_aweme_ids([aweme_id]) else set()

    return VideoDetail(
        aweme_id=row["aweme_id"],
        title=row["title"] or "",
        cover_url=row["cover_url"] or "",
        creator_hash=row["creator_hash"] or "",
        nickname=row["nickname"] or "",
        liked_count=row["liked_count"] or "0",
        create_time=row["create_time"] or 0,
        has_script=bool(row["has_script"]),
        has_video=bool(has_video),
        is_favorite=bool(row["is_favorite"]),
        desc=row["desc"] or "",
        collected_count=row["collected_count"] or "0",
        comment_count=row["comment_count"] or "0",
        share_count=row["share_count"] or "0",
        aweme_url=row["aweme_url"] or "",
        script_content=row["script_content"],
        categories=categories,
    )


@router.get("/videos/{aweme_id}/stream")
async def stream_video(aweme_id: str, request: Request):
    """视频流播放,支持 HTTP Range 请求(206 Partial Content)。
    Args:
        aweme_id: 视频 ID
        request: FastAPI Request(读取 Range 头)
    Returns:
        Response: 200 完整文件 / 206 部分内容
    Raises:
        HTTPException 400: aweme_id 格式非法
        HTTPException 404: 本地视频文件不存在
    核心逻辑:
        - validate_aweme_id 校验路径参数
        - 无 Range 头: 返回 200 + 完整文件字节
        - 有 Range 头: 解析 bytes=start-end, 返回 206 + Content-Range + 对应字节范围
        - end 为空时取文件末尾
    """
    validate_aweme_id(aweme_id)
    path = get_video_path(aweme_id)
    if not path or not os.path.exists(path):
        raise HTTPException(status_code=404, detail="视频文件不存在")

    file_size = os.path.getsize(path)
    range_header = request.headers.get("range")

    if not range_header:
        # 无 Range 头: 返回完整文件
        with open(path, "rb") as f:
            content = f.read()
        return Response(
            content=content,
            media_type="video/mp4",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Length": str(file_size),
            },
        )

    # 解析 Range: bytes=start-end
    try:
        range_spec = range_header.strip().lower()
        if not range_spec.startswith("bytes="):
            raise ValueError("无效的 Range 头")
        range_val = range_spec[6:]
        if "-" not in range_val:
            raise ValueError("无效的 Range 格式")
        start_str, end_str = range_val.split("-", 1)
        start = int(start_str) if start_str else 0
        end = int(end_str) if end_str else file_size - 1
        if start < 0 or start >= file_size:
            raise ValueError("Range 起始位置越界")
        if end >= file_size:
            end = file_size - 1
        if end < start:
            raise ValueError("Range end < start")
    except ValueError:
        return Response(
            content=b"",
            status_code=416,
            media_type="video/mp4",
            headers={"Content-Range": f"bytes */{file_size}"},
        )

    # 读取指定字节范围
    chunk_size = end - start + 1
    with open(path, "rb") as f:
        f.seek(start)
        content = f.read(chunk_size)

    return Response(
        content=content,
        status_code=206,
        media_type="video/mp4",
        headers={
            "Accept-Ranges": "bytes",
            "Content-Range": f"bytes {start}-{end}/{file_size}",
            "Content-Length": str(chunk_size),
        },
    )
