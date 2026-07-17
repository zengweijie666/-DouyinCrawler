# -*- coding: utf-8 -*-
# 文件名: test_schema.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 数据模型与迁移脚本单元测试(新增表/creator 聚合/favorite CRUD)
import pytest
import aiosqlite

from store.sqlite_schema import init_db
from backend.migrate import migrate_creators, sync_fts


async def _fetchone(db, sql, params=()):
    """执行 SELECT 返回首行。
    Args:
        db: aiosqlite.Connection
        sql: SQL 语句
        params: 参数元组
    Returns:
        tuple | None
    核心逻辑: 封装 cursor.execute + fetchone, 测试辅助函数。
    """
    cursor = await db.execute(sql, params)
    try:
        row = await cursor.fetchone()
    finally:
        await cursor.close()
    return row


async def _fetchall(db, sql, params=()):
    """执行 SELECT 返回全部行。
    Args:
        db: aiosqlite.Connection
        sql: SQL 语句
        params: 参数元组
    Returns:
        list[tuple]
    """
    cursor = await db.execute(sql, params)
    try:
        rows = await cursor.fetchall()
    finally:
        await cursor.close()
    return rows


@pytest.mark.asyncio
async def test_new_tables_exist():
    """测试新增表是否正确创建。
    核心断言: creator/category/aweme_category/favorite/scripts_fts 均出现在 sqlite_master 中。
    """
    db = await aiosqlite.connect(":memory:")
    try:
        await init_db(db)
        rows = await _fetchall(
            db,
            "SELECT name FROM sqlite_master WHERE type IN ('table','view') "
            "AND name IN ('creator','category','aweme_category','favorite','scripts_fts')",
        )
        names = {r[0] for r in rows}
        assert names == {"creator", "category", "aweme_category", "favorite", "scripts_fts"}
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_migrate_creators():
    """测试 migrate_creators 聚合逻辑。
    核心断言:
        - 插入 3 条 aweme(2 个不同 creator_hash: hash_a 2 条, hash_b 1 条)
        - 迁移后 creator 表有 2 行
        - hash_a 的 video_count=2, total_liked_count=30(10+20), first_crawl_ts=1000, last_crawl_ts=210
        - hash_b 的 video_count=1
    """
    db = await aiosqlite.connect(":memory:")
    try:
        await init_db(db)
        # 插入 3 条 aweme: hash_a 2 条, hash_b 1 条
        # (aweme_id, title, create_time, creator_hash, nickname, liked_count, last_modify_ts)
        samples = [
            ("a1", "title1", 1000, "hash_a", "userA", "10", 200),
            ("a2", "title2", 1100, "hash_a", "userA", "20", 210),
            ("a3", "title3", 1200, "hash_b", "userB", "30", 220),
        ]
        for s in samples:
            await db.execute(
                "INSERT INTO aweme (aweme_id, title, create_time, creator_hash, nickname, liked_count, last_modify_ts) "
                "VALUES (?,?,?,?,?,?,?)",
                s,
            )
        await db.commit()

        count = await migrate_creators(db)
        assert count == 2

        rows = await _fetchall(db, "SELECT creator_hash, video_count, total_liked_count, first_crawl_ts, last_crawl_ts, nickname FROM creator ORDER BY creator_hash")
        assert len(rows) == 2

        # hash_a 聚合: 2 视频, liked 10+20=30, create_time min 1000, last_modify_ts max 210
        assert rows[0][0] == "hash_a"
        assert rows[0][1] == 2
        assert rows[0][2] == 30
        assert rows[0][3] == 1000
        assert rows[0][4] == 210
        assert rows[0][5] == "userA"

        # hash_b 聚合: 1 视频, liked 30, create_time 1200, last_modify_ts 220
        assert rows[1][0] == "hash_b"
        assert rows[1][1] == 1
        assert rows[1][2] == 30
        assert rows[1][3] == 1200
        assert rows[1][4] == 220
        assert rows[1][5] == "userB"
    finally:
        await db.close()


@pytest.mark.asyncio
async def test_favorite_crud():
    """测试 favorite 表的增删查。
    核心断言: 插入收藏 -> 查询存在且字段正确 -> 删除后查询不到。
    """
    db = await aiosqlite.connect(":memory:")
    try:
        await init_db(db)

        # 插入
        await db.execute("INSERT INTO favorite (aweme_id, created_ts) VALUES (?,?)", ("fav1", 1000))
        await db.commit()

        # 查询
        row = await _fetchone(db, "SELECT aweme_id, created_ts FROM favorite WHERE aweme_id=?", ("fav1",))
        assert row is not None
        assert row[0] == "fav1"
        assert row[1] == 1000

        # 删除
        await db.execute("DELETE FROM favorite WHERE aweme_id=?", ("fav1",))
        await db.commit()

        # 验证已删除
        count_row = await _fetchone(db, "SELECT COUNT(*) FROM favorite WHERE aweme_id=?", ("fav1",))
        assert count_row is not None
        assert count_row[0] == 0
    finally:
        await db.close()
