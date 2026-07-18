# -*- coding: utf-8 -*-
# 文件名: migrate.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 数据库迁移脚本 - 从 aweme 聚合 creator 表 + 全量重建 scripts_fts 全文索引
import asyncio
import os
import sys

import aiosqlite

# 将项目根目录加入 sys.path, 保证 `from store...` 在 `python -m backend.migrate` 时可导入
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from store.sqlite_schema import init_db

# 迁移目标数据库相对路径(项目根目录下)
DB_PATH = os.path.join(_PROJECT_ROOT, "data", "sqlite", "douyin.db")


async def _fetchall(db, sql, params=()):
    """执行 SELECT 并返回所有行。
    Args:
        db: aiosqlite.Connection
        sql: SQL 语句
        params: 参数元组
    Returns:
        list[tuple]: 结果行列表
    核心逻辑: 通过 cursor.fetchall 一次性取回全部结果, 显式关闭 cursor 释放资源。
    """
    cursor = await db.execute(sql, params)
    try:
        rows = await cursor.fetchall()
    finally:
        await cursor.close()
    return rows


async def _fetchone(db, sql, params=()):
    """执行 SELECT 并返回首行。
    Args:
        db: aiosqlite.Connection
        sql: SQL 语句
        params: 参数元组
    Returns:
        tuple | None: 首行结果, 无结果返回 None
    """
    cursor = await db.execute(sql, params)
    try:
        row = await cursor.fetchone()
    finally:
        await cursor.close()
    return row


async def migrate_creators(db) -> int:
    """从 aweme 表聚合生成 creator 表数据。
    Args:
        db: aiosqlite.Connection
    Returns:
        int: 写入 creator 表的行数(即不同 creator_hash 的数量)
    核心逻辑:
        - GROUP BY creator_hash 聚合: video_count=COUNT(*), total_liked_count=SUM(CAST(liked_count AS INTEGER)),
          first_crawl_ts=MIN(create_time), last_crawl_ts=MAX(last_modify_ts), nickname=MAX(nickname)
        - INSERT OR REPLACE 写入 creator 表
        - sec_user_id / avatar_url / signature 暂留空字符串(后续抓取补充)
        - liked_count 为 TEXT, CAST 失败返回 0, COALESCE 兜底 NULL
    注意: 本函数不调 commit, 由调用者统一事务边界(支持事务化迁移)。
    """
    rows = await _fetchall(
        db,
        """
        SELECT
            creator_hash,
            MAX(nickname) AS nickname,
            COUNT(*) AS video_count,
            COALESCE(SUM(CAST(liked_count AS INTEGER)), 0) AS total_liked_count,
            MIN(create_time) AS first_crawl_ts,
            MAX(last_modify_ts) AS last_crawl_ts
        FROM aweme
        WHERE creator_hash IS NOT NULL AND creator_hash != ''
        GROUP BY creator_hash
        """,
    )
    for row in rows:
        creator_hash, nickname, video_count, total_liked_count, first_crawl_ts, last_crawl_ts = row
        await db.execute(
            """
            INSERT OR REPLACE INTO creator
                (creator_hash, sec_user_id, nickname, avatar_url, signature,
                 video_count, total_liked_count, first_crawl_ts, last_crawl_ts)
            VALUES (?,?,?,?,?,?,?,?,?)
            """,
            (
                creator_hash,
                "",                       # sec_user_id 暂留空
                nickname or "",
                "",                       # avatar_url 暂留空
                "",                       # signature 暂留空
                video_count or 0,
                total_liked_count or 0,
                first_crawl_ts,
                last_crawl_ts,
            ),
        )
    return len(rows)


async def sync_fts(db) -> int:
    """全量重建 scripts_fts 全文索引。
    Args:
        db: aiosqlite.Connection
    Returns:
        int: 重建后 scripts_fts 的行数
    核心逻辑:
        - DELETE FROM scripts_fts 清空旧索引(直接操作 FTS 表, 不触发 aweme/script 触发器)
        - 从 aweme LEFT JOIN script 重新填充: 即使没有 script 的 aweme 也建索引(content=NULL)
        - 用于对已有数据(创建触发器前已存在的数据)补建索引
    注意: 本函数不调 commit, 由调用者统一事务边界(支持事务化迁移)。
    """
    await db.execute("DELETE FROM scripts_fts")
    await db.execute(
        """
        INSERT INTO scripts_fts(aweme_id, title, content)
        SELECT a.aweme_id, a.title, s.content
        FROM aweme a
        LEFT JOIN script s ON s.aweme_id = a.aweme_id
        """
    )
    row = await _fetchone(db, "SELECT COUNT(*) FROM scripts_fts")
    return int(row[0]) if row else 0


async def _run() -> None:
    """主流程: 连接 douyin.db -> init_db -> 事务化(migrate_creators + sync_fts) -> 打印统计。
    核心逻辑:
        - 用 aiosqlite 连接 data/sqlite/douyin.db
        - init_db 执行建表与索引(幂等)
        - migrate_creators + sync_fts 包在 BEGIN/COMMIT 事务内, 任一失败 ROLLBACK
        - 打印校验信息
    """
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    db = await aiosqlite.connect(DB_PATH)
    try:
        await init_db(db)

        # 事务化: migrate_creators + sync_fts 必须同时成功或同时回滚
        # 注意: aiosqlite 默认 isolation_level="" (deferred), 显式 BEGIN 控制事务边界
        await db.execute("BEGIN")
        try:
            creator_count = await migrate_creators(db)
            fts_count = await sync_fts(db)
            await db.execute("COMMIT")
        except Exception:
            await db.execute("ROLLBACK")
            raise

        aweme_row = await _fetchone(db, "SELECT COUNT(*) FROM aweme")
        aweme_count = int(aweme_row[0]) if aweme_row else 0
        distinct_row = await _fetchone(
            db,
            "SELECT COUNT(DISTINCT creator_hash) FROM aweme WHERE creator_hash IS NOT NULL AND creator_hash != ''",
        )
        distinct_creators = int(distinct_row[0]) if distinct_row else 0
        script_row = await _fetchone(db, "SELECT COUNT(*) FROM script")
        script_count = int(script_row[0]) if script_row else 0

        print("=" * 60)
        print("[migrate] 数据库迁移完成")
        print(f"[migrate] 数据库路径        : {DB_PATH}")
        print(f"[migrate] aweme 行数        : {aweme_count}")
        print(f"[migrate] script 行数       : {script_count}")
        print(f"[migrate] 不同 creator_hash : {distinct_creators}")
        print(f"[migrate] creator 表写入行数 : {creator_count}")
        print(f"[migrate] scripts_fts 行数  : {fts_count}")
        if creator_count == distinct_creators:
            print("[migrate] 校验通过: creator 行数 == aweme 不同 creator_hash 数")
        else:
            print("[migrate] 警告: creator 行数与 aweme 不同 creator_hash 数不一致!")
        print("=" * 60)
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(_run())
