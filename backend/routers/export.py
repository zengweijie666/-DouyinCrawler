# -*- coding: utf-8 -*-
# 文件名: export.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 导出路由(口播稿 txt / 视频清单 CSV)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /export/script/{aweme_id}    导出口播稿 txt(优先 DB, 回退本地文件)
- GET /export/video-list           导出视频清单 CSV(支持同 /videos 的筛选参数)

CSV 编码用 utf-8-sig(BOM), 保证 Excel 正确显示中文。
"""
import csv
import io
import os
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import PlainTextResponse, StreamingResponse

from backend.db import get_db
from backend.routers._common import get_media_dir, validate_aweme_id  # noqa: F401 (保留复用入口)
from backend.routers.videos import _build_where

router = APIRouter()


def _get_scripts_dir() -> str:
    """返回口播稿文件目录({SAVE_DATA_PATH}/scripts)。
    Returns:
        str: 目录路径
    """
    from config import base_config
    return os.path.join(base_config.SAVE_DATA_PATH, "scripts")


@router.get("/export/script/{aweme_id}")
async def export_script(aweme_id: str):
    """导出口播稿为 txt 文件。
    Args:
        aweme_id: 视频 ID
    Returns:
        PlainTextResponse: text/plain, Content-Disposition 触发下载
    Raises:
        HTTPException 400: aweme_id 格式非法
        HTTPException 404: DB 与本地文件均无口播稿
    核心逻辑:
        - validate_aweme_id 校验路径参数
        - 优先从 script 表取 content
        - 回退读 data/scripts/{aweme_id}_script.txt
        - 设置 Content-Disposition: attachment
    """
    validate_aweme_id(aweme_id)
    db = await get_db()
    content: Optional[str] = None
    # 1) 优先 DB
    cursor = await db.execute("SELECT content FROM script WHERE aweme_id = ?", (aweme_id,))
    row = await cursor.fetchone()
    if row is not None and row["content"]:
        content = row["content"]
    # 2) 回退本地文件
    if not content:
        file_path = os.path.join(_get_scripts_dir(), f"{aweme_id}_script.txt")
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()
    if not content:
        raise HTTPException(status_code=404, detail="该视频暂无口播稿")

    return PlainTextResponse(
        content=content,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{aweme_id}_script.txt"',
        },
    )


@router.get("/export/video-list")
async def export_video_list(
    creator_hash: Optional[str] = Query(None, description="博主哈希筛选"),
    category_id: Optional[int] = Query(None, description="分类 ID 筛选"),
    favorite: Optional[bool] = Query(None, description="仅看收藏"),
    q: Optional[str] = Query(None, description="标题模糊搜索"),
):
    """导出视频清单为 CSV(支持筛选)。
    Args:
        creator_hash: 博主哈希筛选
        category_id: 分类筛选
        favorite: 仅看收藏
        q: 标题模糊搜索
    Returns:
        StreamingResponse: text/csv, Content-Disposition 触发下载
    核心逻辑:
        - 复用 videos._build_where 构造 WHERE
        - 列: aweme_id, title, nickname, categories, liked_count, char_count, aweme_url
        - categories 用 GROUP_CONCAT 子查询聚合
        - utf-8-sig 编码(BOM) 让 Excel 正确显示中文
    """
    db = await get_db()
    where_sql, params = _build_where(creator_hash, category_id, favorite, q)
    join_cat = "LEFT JOIN aweme_category ac ON ac.aweme_id = a.aweme_id" if category_id is not None else ""

    if category_id is not None:
        # category_id 筛选时用 INNER JOIN + DISTINCT
        sql = f"""
            SELECT DISTINCT a.aweme_id, a.title, a.nickname,
                   a.liked_count, a.aweme_url,
                   s.char_count AS char_count,
                   (SELECT GROUP_CONCAT(c.name, ',') FROM aweme_category ac2
                    JOIN category c ON c.id = ac2.category_id
                    WHERE ac2.aweme_id = a.aweme_id) AS categories
            FROM aweme a
            LEFT JOIN script s ON s.aweme_id = a.aweme_id
            INNER JOIN aweme_category ac ON ac.aweme_id = a.aweme_id
            {where_sql}
            ORDER BY a.create_time DESC
        """
    else:
        sql = f"""
            SELECT a.aweme_id, a.title, a.nickname,
                   a.liked_count, a.aweme_url,
                   s.char_count AS char_count,
                   (SELECT GROUP_CONCAT(c.name, ',') FROM aweme_category ac2
                    JOIN category c ON c.id = ac2.category_id
                    WHERE ac2.aweme_id = a.aweme_id) AS categories
            FROM aweme a
            LEFT JOIN script s ON s.aweme_id = a.aweme_id
            LEFT JOIN favorite f ON f.aweme_id = a.aweme_id
            {where_sql}
            ORDER BY a.create_time DESC
        """
    cursor = await db.execute(sql, params)
    rows = await cursor.fetchall()

    # 写 CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["aweme_id", "title", "nickname", "categories", "liked_count", "char_count", "aweme_url"])
    for r in rows:
        writer.writerow([
            r["aweme_id"],
            r["title"] or "",
            r["nickname"] or "",
            r["categories"] or "",
            r["liked_count"] or "0",
            r["char_count"] if r["char_count"] is not None else 0,
            r["aweme_url"] or "",
        ])
    # utf-8-sig 带 BOM, Excel 正确显示中文
    csv_bytes = output.getvalue().encode("utf-8-sig")

    return StreamingResponse(
        io.BytesIO(csv_bytes),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": "attachment; filename=video-list.csv",
        },
    )
