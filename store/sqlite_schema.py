# -*- coding: utf-8 -*-
# 文件名: sqlite_schema.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: sqlite 建表 SQL 定义与初始化

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS aweme (
    aweme_id TEXT PRIMARY KEY,
    aweme_type TEXT,
    title TEXT,
    `desc` TEXT,
    create_time INTEGER,
    creator_hash TEXT,
    nickname TEXT,
    liked_count TEXT,
    collected_count TEXT,
    comment_count TEXT,
    share_count TEXT,
    last_modify_ts INTEGER,
    aweme_url TEXT,
    cover_url TEXT,
    video_download_url TEXT,
    music_download_url TEXT,
    note_download_url TEXT,
    source_keyword TEXT
);

CREATE TABLE IF NOT EXISTS comment (
    comment_id TEXT PRIMARY KEY,
    create_time INTEGER,
    aweme_id TEXT,
    content TEXT,
    creator_hash TEXT,
    nickname TEXT,
    sub_comment_count TEXT,
    like_count INTEGER,
    last_modify_ts INTEGER,
    parent_comment_id TEXT,
    pictures TEXT
);

CREATE TABLE IF NOT EXISTS script (
    aweme_id TEXT PRIMARY KEY,
    content TEXT,
    char_count INTEGER,
    create_time INTEGER,
    last_modify_ts INTEGER
);

CREATE INDEX IF NOT EXISTS idx_comment_aweme_id ON comment(aweme_id);
"""


async def init_db(db) -> None:
    """初始化数据库表。
    Args:
        db: aiosqlite.Connection
    """
    await db.executescript(SCHEMA_SQL)
    await db.commit()
