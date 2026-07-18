# -*- coding: utf-8 -*-
# 文件名: categories.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 分类管理路由(CRUD / 视频归类 / 关键词自动归类建议)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET    /categories                      分类列表(含 video_count, sort_order 升序)
- POST   /categories                      创建分类
- PUT    /categories/{id}                 更新分类
- DELETE /categories/{id}                 删除分类(级联删 aweme_category 关联)
- POST   /videos/{aweme_id}/categories    视频归类(批量 INSERT OR REPLACE)
- GET    /videos/{aweme_id}/categories    获取视频已关联分类
- POST   /categories/{id}/auto-classify   按关键词自动归类(返回建议, confirm=true 落库)
"""
import time
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.db import db_lock, get_db
from backend.routers._common import validate_aweme_id
from backend.schemas import Category

router = APIRouter()


class CategoryCreate(BaseModel):
    """创建分类请求体。"""
    name: str = Field(..., description="分类名称(唯一)")
    color: Optional[str] = Field(None, description="颜色 HEX")
    sort_order: Optional[int] = Field(None, description="排序权重")
    keywords: Optional[str] = Field(None, description="自动归类关键词(逗号分隔)")


class CategoryUpdate(BaseModel):
    """更新分类请求体(全部可选)。"""
    name: Optional[str] = None
    color: Optional[str] = None
    sort_order: Optional[int] = None
    keywords: Optional[str] = None


class VideoCategoryAssign(BaseModel):
    """视频归类请求体。"""
    category_ids: List[int] = Field(default_factory=list, description="分类 ID 列表")


class AutoClassifyResult(BaseModel):
    """单条自动归类建议。"""
    aweme_id: str
    title: str
    matched_keyword: str


@router.get("/categories", response_model=List[Category])
async def list_categories():
    """分类列表, 按 sort_order 升序, 含各分类下视频数。
    Returns:
        List[Category]
    核心逻辑:
        - LEFT JOIN 聚合 COUNT(aweme_category) AS video_count
        - 无分类视频不影响结果(LEFT JOIN)
    """
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT c.id, c.name, c.color, c.sort_order, c.keywords,
               COUNT(ac.aweme_id) AS video_count
        FROM category c
        LEFT JOIN aweme_category ac ON ac.category_id = c.id
        GROUP BY c.id
        ORDER BY c.sort_order ASC, c.id ASC
        """
    )
    rows = await cursor.fetchall()
    return [Category(**dict(r)) for r in rows]


async def _get_category_or_404(db, category_id: int) -> dict:
    """按 id 查分类, 不存在则抛 404。
    Args:
        db: aiosqlite.Connection
        category_id: 分类 ID
    Returns:
        dict: 分类行
    Raises:
        HTTPException 404
    """
    cursor = await db.execute("SELECT * FROM category WHERE id = ?", (category_id,))
    row = await cursor.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="分类不存在")
    return dict(row)


@router.post("/categories", response_model=Category)
async def create_category(body: CategoryCreate):
    """创建分类。
    Args:
        body: CategoryCreate
    Returns:
        Category
    Raises:
        HTTPException 400: 名称重复(UNIQUE 约束)
    核心逻辑: INSERT 后用 lastrowid 回查。
    """
    db = await get_db()
    async with db_lock():
        try:
            cursor = await db.execute(
                "INSERT INTO category(name, color, sort_order, keywords) VALUES(?, ?, ?, ?)",
                (body.name, body.color or "#6b7280", body.sort_order or 0, body.keywords),
            )
            await db.commit()
        except Exception as e:
            await db.rollback()
            # UNIQUE 约束冲突
            if "UNIQUE" in str(e).upper():
                raise HTTPException(status_code=400, detail=f"分类名称已存在: {body.name}")
            raise
        new_id = cursor.lastrowid
    # 回查
    cursor = await db.execute(
        """
        SELECT c.id, c.name, c.color, c.sort_order, c.keywords,
               COUNT(ac.aweme_id) AS video_count
        FROM category c
        LEFT JOIN aweme_category ac ON ac.category_id = c.id
        WHERE c.id = ?
        GROUP BY c.id
        """,
        (new_id,),
    )
    row = await cursor.fetchone()
    return Category(**dict(row))


@router.put("/categories/{id}", response_model=Category)
async def update_category(id: int, body: CategoryUpdate):
    """更新分类(部分字段)。
    Args:
        id: 分类 ID
        body: CategoryUpdate(字段全可选)
    Returns:
        Category
    Raises:
        HTTPException 404: 分类不存在
        HTTPException 400: 名称重复
    核心逻辑: 用 COALESCE 只更新非 None 字段。
    """
    db = await get_db()
    await _get_category_or_404(db, id)
    async with db_lock():
        try:
            await db.execute(
                """
                UPDATE category SET
                    name = COALESCE(?, name),
                    color = COALESCE(?, color),
                    sort_order = COALESCE(?, sort_order),
                    keywords = COALESCE(?, keywords)
                WHERE id = ?
                """,
                (body.name, body.color, body.sort_order, body.keywords, id),
            )
            await db.commit()
        except Exception as e:
            await db.rollback()
            if "UNIQUE" in str(e).upper():
                raise HTTPException(status_code=400, detail="分类名称已存在")
            raise
    # 回查
    cursor = await db.execute(
        """
        SELECT c.id, c.name, c.color, c.sort_order, c.keywords,
               COUNT(ac.aweme_id) AS video_count
        FROM category c
        LEFT JOIN aweme_category ac ON ac.category_id = c.id
        WHERE c.id = ?
        GROUP BY c.id
        """,
        (id,),
    )
    row = await cursor.fetchone()
    return Category(**dict(row))


@router.delete("/categories/{id}")
async def delete_category(id: int):
    """删除分类, 级联删除 aweme_category 关联。
    Args:
        id: 分类 ID
    Returns:
        dict: {"ok": true}
    核心逻辑: 先删 aweme_category, 再删 category(外键无约束, 手动级联)。
    """
    db = await get_db()
    async with db_lock():
        await db.execute("DELETE FROM aweme_category WHERE category_id = ?", (id,))
        await db.execute("DELETE FROM category WHERE id = ?", (id,))
        await db.commit()
    return {"ok": True}


@router.post("/videos/{aweme_id}/categories")
async def assign_video_categories(aweme_id: str, body: VideoCategoryAssign):
    """视频归类: 覆盖式写入 aweme_category(先删旧关联再批量 INSERT)。
    Args:
        aweme_id: 视频 ID
        body: VideoCategoryAssign(category_ids)
    Returns:
        dict: {"ok": true}
    Raises:
        HTTPException 400: aweme_id 格式非法
    核心逻辑: 覆盖语义 - DELETE 旧关联后批量 INSERT 新关联,
             DELETE + INSERT 在同一 commit 内, 保证原子性。
    """
    validate_aweme_id(aweme_id)
    db = await get_db()
    async with db_lock():
        # 先删除旧关联(覆盖式语义)
        await db.execute("DELETE FROM aweme_category WHERE aweme_id = ?", (aweme_id,))
        for cid in body.category_ids:
            await db.execute(
                "INSERT OR REPLACE INTO aweme_category(aweme_id, category_id) VALUES(?, ?)",
                (aweme_id, cid),
            )
        await db.commit()
    return {"ok": True}


@router.get("/videos/{aweme_id}/categories", response_model=List[Category])
async def get_video_categories(aweme_id: str):
    """获取视频已关联的分类列表。
    Args:
        aweme_id: 视频 ID
    Returns:
        List[Category]
    Raises:
        HTTPException 400: aweme_id 格式非法
    核心逻辑: JOIN aweme_category 取该视频的分类。
    """
    validate_aweme_id(aweme_id)
    db = await get_db()
    cursor = await db.execute(
        """
        SELECT c.id, c.name, c.color, c.sort_order, c.keywords,
               COUNT(ac2.aweme_id) AS video_count
        FROM category c
        INNER JOIN aweme_category ac ON ac.category_id = c.id
        LEFT JOIN aweme_category ac2 ON ac2.category_id = c.id
        WHERE ac.aweme_id = ?
        GROUP BY c.id
        ORDER BY c.sort_order ASC, c.id ASC
        """,
        (aweme_id,),
    )
    rows = await cursor.fetchall()
    return [Category(**dict(r)) for r in rows]


@router.post("/categories/{id}/auto-classify", response_model=List[AutoClassifyResult])
async def auto_classify(id: int, confirm: bool = False):
    """按关键词自动归类: 分页扫描所有视频的 title + script content, 返回匹配建议。
    Args:
        id: 分类 ID
        confirm: true 时直接批量落库(INSERT OR REPLACE), false 仅返回建议
    Returns:
        List[AutoClassifyResult]: [{aweme_id, title, matched_keyword}]
    核心逻辑:
        - 读取分类 keywords(逗号分隔)
        - 分页扫描视频 title + script.content(PAGE_SIZE=500, 避免一次性加载大量数据)
        - 简单 in 匹配(子串包含), 一个视频只记录第一个匹配的关键词
        - confirm=true 时批量 INSERT OR REPLACE 到 aweme_category
    """
    db = await get_db()
    cat = await _get_category_or_404(db, id)
    keywords_str = cat.get("keywords") or ""
    # 拆分关键词, 去空去重
    keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]
    if not keywords:
        return []

    # 分页扫描视频 title + script content, 避免一次性 fetchall 大量数据导致内存压力
    PAGE_SIZE = 500
    offset = 0
    suggestions: List[AutoClassifyResult] = []
    matched_aweme_ids: List[str] = []
    while True:
        cursor = await db.execute(
            """
            SELECT a.aweme_id, a.title, s.content
            FROM aweme a
            LEFT JOIN script s ON s.aweme_id = a.aweme_id
            ORDER BY a.aweme_id
            LIMIT ? OFFSET ?
            """,
            (PAGE_SIZE, offset),
        )
        rows = await cursor.fetchall()
        if not rows:
            break
        for r in rows:
            title = r["title"] or ""
            content = r["content"] or ""
            haystack = title + "\n" + content
            for kw in keywords:
                if kw in haystack:
                    suggestions.append(
                        AutoClassifyResult(
                            aweme_id=r["aweme_id"],
                            title=title,
                            matched_keyword=kw,
                        )
                    )
                    matched_aweme_ids.append(r["aweme_id"])
                    break  # 一个视频只记录第一个匹配的关键词
        offset += PAGE_SIZE
        if len(rows) < PAGE_SIZE:
            break

    # confirm=true 直接落库
    if confirm and matched_aweme_ids:
        async with db_lock():
            for aweme_id in matched_aweme_ids:
                await db.execute(
                    "INSERT OR REPLACE INTO aweme_category(aweme_id, category_id) VALUES(?, ?)",
                    (aweme_id, id),
                )
            await db.commit()

    return suggestions
