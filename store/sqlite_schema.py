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

-- ===== Task1 新增: creator / category / aweme_category / favorite =====
CREATE TABLE IF NOT EXISTS creator (
    creator_hash TEXT PRIMARY KEY,
    sec_user_id TEXT,
    nickname TEXT,
    avatar_url TEXT,
    signature TEXT,
    video_count INTEGER DEFAULT 0,
    total_liked_count INTEGER DEFAULT 0,
    first_crawl_ts INTEGER,
    last_crawl_ts INTEGER
);

CREATE TABLE IF NOT EXISTS category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    color TEXT DEFAULT '#6b7280',
    sort_order INTEGER DEFAULT 0,
    keywords TEXT
);

CREATE TABLE IF NOT EXISTS aweme_category (
    aweme_id TEXT,
    category_id INTEGER,
    PRIMARY KEY(aweme_id, category_id)
);

CREATE TABLE IF NOT EXISTS favorite (
    aweme_id TEXT PRIMARY KEY,
    created_ts INTEGER
);

-- ===== FTS5 全文索引(unicode61 分词; 查询时用 jieba 预处理) =====
-- aweme_id 仍作为普通列写入, 不影响 title/content 的全文检索
CREATE VIRTUAL TABLE IF NOT EXISTS scripts_fts USING fts5(
    aweme_id,
    title,
    content,
    tokenize='unicode61'
);

-- ===== 触发器: 保持 scripts_fts 与 aweme/script 同步 =====
-- aweme INSERT 后: title 入索引, content 取自 script(LEFT JOIN 语义)
CREATE TRIGGER IF NOT EXISTS aweme_ai AFTER INSERT ON aweme BEGIN
    INSERT INTO scripts_fts(aweme_id, title, content)
    VALUES (new.aweme_id, new.title, (SELECT content FROM script WHERE aweme_id = new.aweme_id));
END;

-- aweme UPDATE 后: 删旧行再插新行(FTS5 不支持 UPDATE)
CREATE TRIGGER IF NOT EXISTS aweme_au AFTER UPDATE ON aweme BEGIN
    DELETE FROM scripts_fts WHERE aweme_id = old.aweme_id;
    INSERT INTO scripts_fts(aweme_id, title, content)
    VALUES (new.aweme_id, new.title, (SELECT content FROM script WHERE aweme_id = new.aweme_id));
END;

-- aweme DELETE 后: 从索引删除
CREATE TRIGGER IF NOT EXISTS aweme_ad AFTER DELETE ON aweme BEGIN
    DELETE FROM scripts_fts WHERE aweme_id = old.aweme_id;
END;

-- script INSERT 后: 更新 content(保留 aweme.title)
CREATE TRIGGER IF NOT EXISTS script_ai AFTER INSERT ON script BEGIN
    DELETE FROM scripts_fts WHERE aweme_id = new.aweme_id;
    INSERT INTO scripts_fts(aweme_id, title, content)
    VALUES (new.aweme_id, (SELECT title FROM aweme WHERE aweme_id = new.aweme_id), new.content);
END;

-- script UPDATE 后: 更新 content
CREATE TRIGGER IF NOT EXISTS script_au AFTER UPDATE ON script BEGIN
    DELETE FROM scripts_fts WHERE aweme_id = new.aweme_id;
    INSERT INTO scripts_fts(aweme_id, title, content)
    VALUES (new.aweme_id, (SELECT title FROM aweme WHERE aweme_id = new.aweme_id), new.content);
END;

-- script DELETE 后: 清空对应 content(保留 aweme_id 与 title)
CREATE TRIGGER IF NOT EXISTS script_ad AFTER DELETE ON script BEGIN
    DELETE FROM scripts_fts WHERE aweme_id = old.aweme_id;
    INSERT INTO scripts_fts(aweme_id, title, content)
    VALUES (old.aweme_id, (SELECT title FROM aweme WHERE aweme_id = old.aweme_id), NULL);
END;

-- ===== 新增索引 =====
CREATE INDEX IF NOT EXISTS idx_aweme_creator_hash ON aweme(creator_hash);
CREATE INDEX IF NOT EXISTS idx_aweme_create_time ON aweme(create_time);
CREATE INDEX IF NOT EXISTS idx_aweme_category_aweme_id ON aweme_category(aweme_id);
CREATE INDEX IF NOT EXISTS idx_aweme_category_category_id ON aweme_category(category_id);
"""


async def init_db(db) -> None:
    """初始化数据库表。
    Args:
        db: aiosqlite.Connection
    """
    await db.executescript(SCHEMA_SQL)
    # Task7 新增索引: 加速按时间排序与增量更新查询
    await db.execute(
        "CREATE INDEX IF NOT EXISTS idx_aweme_last_modify_ts ON aweme(last_modify_ts)"
    )
    await db.execute(
        "CREATE INDEX IF NOT EXISTS idx_favorite_created_ts ON favorite(created_ts)"
    )
    await db.commit()
