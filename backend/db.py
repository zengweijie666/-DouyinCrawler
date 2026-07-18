# -*- coding: utf-8 -*-
# 文件名: db.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 后端 API 专用的 aiosqlite 连接单例(独立于 store/douyin_store.py)
"""
后端 API 服务使用独立的 sqlite 连接, 与抓取进程(store/douyin_store.py)解耦:
- 避免连接对象在多进程间共享导致的并发问题
- 后端只读为主, 偶尔写收藏/分类, 与抓取进程的写操作互不干扰
- 写操作通过 asyncio.Lock 串行化, 避免与触发器/事务冲突
"""
import asyncio
import os
import sys
from typing import Optional

import aiosqlite

# 将项目根目录加入 sys.path, 保证 `from store.sqlite_schema import init_db` 可导入
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from store.sqlite_schema import init_db  # noqa: E402

# 数据库路径: 项目根目录下 data/sqlite/douyin.db (与抓取进程共用同一份 db 文件)
DB_PATH = os.path.join(_PROJECT_ROOT, "data", "sqlite", "douyin.db")

# 后端独立连接单例
_db_conn: Optional[aiosqlite.Connection] = None
# 写操作互斥锁(单连接场景下保护事务串行化)
_db_lock = asyncio.Lock()


async def get_db() -> aiosqlite.Connection:
    """获取后端 sqlite 连接单例(懒加载)。
    Returns:
        aiosqlite.Connection: 已初始化表结构的连接, row_factory=aiosqlite.Row
    核心逻辑:
        - 双重检查锁避免重复创建
        - 设置 row_factory=aiosqlite.Row, 支持按列名取值(row["aweme_id"])
        - 调用 init_db 确保表/触发器/索引存在(若已存在则幂等)
        - 启用 WAL 模式 + busy_timeout, 避免抓取进程写与后端读的锁冲突
    """
    global _db_conn
    if _db_conn is None:
        async with _db_lock:
            if _db_conn is None:
                # 确保目录存在
                os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
                _db_conn = await aiosqlite.connect(DB_PATH)
                _db_conn.row_factory = aiosqlite.Row
                await init_db(_db_conn)
                # 启用 WAL 模式 + busy_timeout, 避免并发读写锁库
                await _db_conn.execute("PRAGMA journal_mode=WAL")
                await _db_conn.execute("PRAGMA busy_timeout=5000")
                await _db_conn.execute("PRAGMA synchronous=NORMAL")
                await _db_conn.execute("PRAGMA foreign_keys=ON")
    return _db_conn


async def close_db() -> None:
    """关闭后端 sqlite 连接。
    核心逻辑: 提交未完成事务 -> close -> 置 None, 供 FastAPI lifespan 关闭时调用。
    """
    global _db_conn
    if _db_conn is not None:
        async with _db_lock:
            if _db_conn is not None:
                await _db_conn.commit()
                await _db_conn.close()
                _db_conn = None


def db_lock() -> asyncio.Lock:
    """获取写操作互斥锁。
    Returns:
        asyncio.Lock: 用于保护写事务的锁
    使用示例:
        async with db_lock():
            await db.execute("INSERT ...")
            await db.commit()
    """
    return _db_lock
