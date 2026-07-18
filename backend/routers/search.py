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
- FTS5 MATCH 表达式中每个 token 用双引号包裹为字面量, 避免特殊字符触发语法
- snippet() 生成高亮片段, rank 为 BM25 得分
- jieba 首次加载较慢, 采用懒加载(线程安全)避免模块导入阻塞
- snippet 输出做 HTML 转义, 保留 <mark> 高亮标签, 防止 XSS
"""
import html
import logging
import re
import threading
from typing import List

import jieba
from fastapi import APIRouter, Query

from backend.db import get_db
from backend.routers._common import scan_existing_video_aweme_ids
from backend.schemas import PaginatedResponse, SearchResult

# jieba 懒加载(线程安全): 模块导入时不初始化, 首次搜索时才 initialize
jieba.setLogLevel(logging.WARNING)

_jieba_init_lock = threading.Lock()
_jieba_initialized = False

# 匹配 <mark>...</mark> 标签(用于 snippet 转义时保留高亮)
_MARK_PATTERN = re.compile(r'(<mark>.*?</mark>)', re.DOTALL)


def _ensure_jieba_initialized() -> None:
    """懒加载 jieba 词典(线程安全)。
    核心逻辑: 首次调用时 initialize, 后续直接返回。采用双检锁避免重复初始化。
    """
    global _jieba_initialized
    if _jieba_initialized:
        return
    with _jieba_init_lock:
        if not _jieba_initialized:
            jieba.initialize()
            _jieba_initialized = True


def _build_match_expr(tokens: list[str]) -> str:
    """构造 FTS5 MATCH 表达式,每个 token 用双引号包裹并转义内部双引号。
    Args:
        tokens: jieba 分词后的 token 列表
    Returns:
        str: FTS5 MATCH 表达式,如 `"算法" "动态规划"`
    核心逻辑:
        - 每个 token 用 "..." 包裹,作为字面量匹配(不触发前缀通配等)
        - 内部双引号 " 转义为 ""(FTS5 转义规则)
        - 空 token 跳过
    """
    escaped = []
    for tok in tokens:
        tok = tok.strip()
        if not tok:
            continue
        # 转义内部双引号: " -> ""
        tok_escaped = tok.replace('"', '""')
        escaped.append(f'"{tok_escaped}"')
    return " ".join(escaped)


def _escape_snippet(snippet: str) -> str:
    """对 FTS5 snippet 输出做 HTML 转义,保留 <mark> 标签。
    Args:
        snippet: FTS5 snippet 函数输出的字符串,含 <mark>...</mark> 高亮标签
    Returns:
        str: 转义后的字符串,<mark> 标签保留,其余 HTML 字符转义
    核心逻辑:
        - 用正则分割出 <mark>...</mark> 段与普通段
        - 普通段用 html.escape 转义 < >& " '
        - <mark> 段保留原样
        - 重新拼接
    """
    parts = _MARK_PATTERN.split(snippet)
    result = []
    for i, part in enumerate(parts):
        # 偶数索引是非 <mark> 段, 奇数索引是 <mark>...</mark> 段
        if i % 2 == 0:
            result.append(html.escape(part, quote=True))
        else:
            result.append(part)
    return "".join(result)


router = APIRouter()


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
        - snippet 输出做 HTML 转义, 保留 <mark>, 防止 XSS
        - 分页用 OFFSET
    """
    if not q or not q.strip():
        return PaginatedResponse[SearchResult](items=[], total=0, page=page, page_size=page_size)

    # 懒加载 jieba(首次调用时 initialize)
    _ensure_jieba_initialized()

    # jieba 分词 + 去重保序
    tokens = [t for t in jieba.cut_for_search(q) if t.strip()]
    seen = set()
    uniq_tokens = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            uniq_tokens.append(t)

    match_expr = _build_match_expr(uniq_tokens)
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
            snippet=_escape_snippet(r["snippet"] or ""),
            creator_hash=r["creator_hash"] or "",
            nickname=r["nickname"] or "",
            score=float(r["rank"]) if r["rank"] is not None else 0.0,
        )
        for r in rows
    ]
    return PaginatedResponse[SearchResult](items=items, total=total, page=page, page_size=page_size)
