# -*- coding: utf-8 -*-
# 文件名: search.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 全文搜索路由(jieba 分词 + FTS5 MATCH)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- GET /search  全文搜索(q + page + page_size)

核心逻辑:
- jieba.cut_for_search(q) 对查询词分词, 用空格连接
- FTS5 MATCH 表达式中空格分隔的多个词默认 AND 语义(更精确)
- snippet() 生成高亮片段, rank 为 BM25 得分
- jieba 首次加载较慢, 在模块级 initialize() 预热一次
"""
import logging
from typing import List

import jieba
from fastapi import APIRouter, Query

from backend.db import get_db
from backend.routers._common import scan_existing_video_aweme_ids
from backend.schemas import PaginatedResponse, SearchResult

# 模块级初始化 jieba(只执行一次, 避免 API 首次请求延迟)
jieba.setLogLevel(logging.WARNING)
jieba.initialize()

router = APIRouter()


def _build_match_expr(q: str) -> str:
    """用 jieba 分词构造 FTS5 MATCH 表达式。
    Args:
        q: 原始查询字符串
    Returns:
        str: 分词后空格连接的字符串(FTS5 默认 AND 语义)
    核心逻辑:
        - jieba.cut_for_search 适合搜索引擎分词(更细粒度)
        - 过滤空白词, 去重
        - 用空格连接(FTS5 会按 token 匹配)
    """
    tokens = [t for t in jieba.cut_for_search(q) if t.strip()]
    # 去重保序
    seen = set()
    uniq_tokens = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            uniq_tokens.append(t)
    return " ".join(uniq_tokens)


@router.get("/search", response_model=PaginatedResponse[SearchResult])
async def search(
    q: str = Query("", description="搜索关键词"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
):
    """全文搜索视频标题与口播稿内容。
    Args:
        q: 关键词(空则返回空列表)
        page: 页码
        page_size: 每页条数
    Returns:
        PaginatedResponse[SearchResult]
    核心逻辑:
        - q 空 → 返回空 items, total=0
        - jieba 分词 → FTS5 MATCH
        - JOIN aweme 取 title/creator_hash/nickname(FTS 表里的 title 可能滞后,
          以 aweme 表为准)
        - snippet 高亮 content 列(列索引 2)
        - 分页用 OFFSET
    """
    if not q or not q.strip():
        return PaginatedResponse[SearchResult](items=[], total=0, page=page, page_size=page_size)

    match_expr = _build_match_expr(q)
    if not match_expr:
        return PaginatedResponse[SearchResult](items=[], total=0, page=page, page_size=page_size)

    db = await get_db()
    offset = (page - 1) * page_size

    # 先查总数
    cur_total = await db.execute(
        "SELECT COUNT(*) AS c FROM scripts_fts WHERE scripts_fts MATCH ?",
        (match_expr,),
    )
    row_total = await cur_total.fetchone()
    total = row_total["c"] if row_total else 0

    if total == 0:
        return PaginatedResponse[SearchResult](items=[], total=0, page=page, page_size=page_size)

    # 查当前页(snippet 高亮 content 列, 列索引 2; rank 为 BM25 得分)
    cursor = await db.execute(
        """
        SELECT f.aweme_id,
               a.title AS title,
               snippet(scripts_fts, 2, '<mark>', '</mark>', '...', 20) AS snippet,
               f.rank AS rank,
               a.creator_hash AS creator_hash,
               a.nickname AS nickname
        FROM scripts_fts f
        LEFT JOIN aweme a ON a.aweme_id = f.aweme_id
        WHERE scripts_fts MATCH ?
        ORDER BY f.rank
        LIMIT ? OFFSET ?
        """,
        (match_expr, page_size, offset),
    )
    rows = await cursor.fetchall()
    items: List[SearchResult] = [
        SearchResult(
            aweme_id=r["aweme_id"],
            title=r["title"] or "",
            snippet=r["snippet"] or "",
            creator_hash=r["creator_hash"] or "",
            nickname=r["nickname"] or "",
            score=float(r["rank"]) if r["rank"] is not None else 0.0,
        )
        for r in rows
    ]
    return PaginatedResponse[SearchResult](items=items, total=total, page=page, page_size=page_size)
