# -*- coding: utf-8 -*-
# 文件名: douyin_store.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音数据存储(jsonl + sqlite + 媒体),轻量重写
import asyncio
import json
import os
import pathlib
import time
from datetime import datetime
from typing import Dict, List, Optional

import aiofiles
import aiosqlite

import config
from var import source_keyword_var
from tools import utils
from tools.user_hash import anonymize_user_id, mask_nickname
from .sqlite_schema import init_db
from .media_store import DouYinImage, DouYinVideo

# sqlite 连接单例
_db_conn: Optional[aiosqlite.Connection] = None
_db_lock = asyncio.Lock()

# jsonl 并发写入锁: 保护 contents/comments/creators 三种 jsonl 文件的并发追加
# 避免多任务交叉写入导致行混乱(同一文件被多个协程同时 aiofiles.open "a" 可能交错)
_jsonl_lock = asyncio.Lock()


async def get_db() -> aiosqlite.Connection:
    """获取 sqlite 连接单例。
    Returns:
        aiosqlite.Connection
    """
    global _db_conn
    if _db_conn is None:
        async with _db_lock:
            if _db_conn is None:
                db_path = os.path.join(config.SAVE_DATA_PATH, "sqlite", "douyin.db")
                pathlib.Path(os.path.dirname(db_path)).mkdir(parents=True, exist_ok=True)
                _db_conn = await aiosqlite.connect(db_path)
                await init_db(_db_conn)
    return _db_conn


async def close_db() -> None:
    """关闭 sqlite 连接。"""
    global _db_conn
    if _db_conn is not None:
        await _db_conn.commit()
        await _db_conn.close()
        _db_conn = None


def _jsonl_path(item_type: str) -> str:
    """获取 jsonl 文件路径。
    Args:
        item_type: contents | comments | creators
    Returns:
        文件路径字符串
    """
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(config.SAVE_DATA_PATH, "jsonl", f"douyin_{item_type}_{date_str}.jsonl")
    pathlib.Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
    return path


async def _write_jsonl(item: Dict, item_type: str) -> None:
    """追加写入 jsonl。
    Args:
        item: 数据字典
        item_type: contents | comments | creators
    核心逻辑:
        - 用模块级 _jsonl_lock 串行化并发写入, 避免行交叉
        - aiofiles.open "a" 模式追加, 每行一个 json
    """
    path = _jsonl_path(item_type)
    async with _jsonl_lock:
        async with aiofiles.open(path, "a", encoding="utf-8") as f:
            await f.write(json.dumps(item, ensure_ascii=False) + "\n")


def _extract_note_image_list(aweme_detail: Dict) -> List[str]:
    """提取图文作品的图片 URL 列表。
    Args:
        aweme_detail: 抖音作品详情
    Returns:
        图片 URL 列表
    """
    images_res: List[str] = []
    images: List[Dict] = aweme_detail.get("images", [])
    if not images:
        return []
    for image in images:
        image_url_list = image.get("url_list", [])
        if image_url_list:
            images_res.append(image_url_list[-1])
    return images_res


def _extract_comment_image_list(comment_item: Dict) -> List[str]:
    """提取评论图片 URL 列表。
    Args:
        comment_item: 抖音评论
    Returns:
        图片 URL 列表
    """
    images_res: List[str] = []
    image_list: List[Dict] = comment_item.get("image_list", [])
    if not image_list:
        return []
    for image in image_list:
        image_url_list = image.get("origin_url", {}).get("url_list", [])
        if image_url_list and len(image_url_list) > 1:
            images_res.append(image_url_list[1])
    return images_res


def _extract_content_cover_url(aweme_detail: Dict) -> str:
    """提取视频封面 URL。
    Args:
        aweme_detail: 抖音作品详情
    Returns:
        封面 URL
    """
    res_cover_url = ""
    video_item = aweme_detail.get("video", {})
    raw_cover_url_list = (video_item.get("raw_cover", {}) or video_item.get("origin_cover", {})).get("url_list", [])
    if raw_cover_url_list and len(raw_cover_url_list) > 1:
        res_cover_url = raw_cover_url_list[1]
    return res_cover_url


def _extract_video_download_url(aweme_detail: Dict) -> str:
    """提取视频下载 URL。
    Args:
        aweme_detail: 抖音作品详情
    Returns:
        视频 URL
    """
    video_item = aweme_detail.get("video", {})
    url_h264_list = video_item.get("play_addr_h264", {}).get("url_list", [])
    url_256_list = video_item.get("play_addr_256", {}).get("url_list", [])
    url_list = video_item.get("play_addr", {}).get("url_list", [])
    actual_url_list = url_h264_list or url_256_list or url_list
    if not actual_url_list or len(actual_url_list) < 2:
        return ""
    return actual_url_list[-1]


def _extract_music_download_url(aweme_detail: Dict) -> str:
    """提取音乐下载 URL。
    Args:
        aweme_detail: 抖音作品详情
    Returns:
        音乐 URL
    """
    music_item = aweme_detail.get("music", {})
    play_url = music_item.get("play_url", {})
    return play_url.get("uri", "")


async def _save_aweme_to_sqlite(content_item: Dict) -> None:
    """保存作品到 sqlite(存在则更新)。
    Args:
        content_item: 作品数据
    """
    db = await get_db()
    aweme_id = content_item.get("aweme_id")
    await db.execute(
        """INSERT INTO aweme (aweme_id, aweme_type, title, `desc`, create_time, creator_hash,
           nickname, liked_count, collected_count, comment_count, share_count, last_modify_ts,
           aweme_url, cover_url, video_download_url, music_download_url, note_download_url, source_keyword)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(aweme_id) DO UPDATE SET
           aweme_type=excluded.aweme_type, title=excluded.title, `desc`=excluded.`desc`,
           create_time=excluded.create_time, creator_hash=excluded.creator_hash,
           nickname=excluded.nickname, liked_count=excluded.liked_count,
           collected_count=excluded.collected_count, comment_count=excluded.comment_count,
           share_count=excluded.share_count, last_modify_ts=excluded.last_modify_ts,
           aweme_url=excluded.aweme_url, cover_url=excluded.cover_url,
           video_download_url=excluded.video_download_url,
           music_download_url=excluded.music_download_url,
           note_download_url=excluded.note_download_url,
           source_keyword=excluded.source_keyword""",
        (
            aweme_id, content_item.get("aweme_type"), content_item.get("title"),
            content_item.get("desc"), content_item.get("create_time"),
            content_item.get("creator_hash"), content_item.get("nickname"),
            content_item.get("liked_count"), content_item.get("collected_count"),
            content_item.get("comment_count"), content_item.get("share_count"),
            content_item.get("last_modify_ts"), content_item.get("aweme_url"),
            content_item.get("cover_url"), content_item.get("video_download_url"),
            content_item.get("music_download_url"), content_item.get("note_download_url"),
            content_item.get("source_keyword")
        )
    )
    await db.commit()


async def _save_comment_to_sqlite(comment_item: Dict) -> None:
    """保存评论到 sqlite。
    Args:
        comment_item: 评论数据
    """
    db = await get_db()
    comment_id = comment_item.get("comment_id")
    await db.execute(
        """INSERT INTO comment (comment_id, create_time, aweme_id, content, creator_hash,
           nickname, sub_comment_count, like_count, last_modify_ts, parent_comment_id, pictures)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(comment_id) DO UPDATE SET
           content=excluded.content, last_modify_ts=excluded.last_modify_ts""",
        (
            comment_id, comment_item.get("create_time"), comment_item.get("aweme_id"),
            comment_item.get("content"), comment_item.get("creator_hash"),
            comment_item.get("nickname"), comment_item.get("sub_comment_count"),
            comment_item.get("like_count"), comment_item.get("last_modify_ts"),
            comment_item.get("parent_comment_id"), comment_item.get("pictures")
        )
    )
    await db.commit()


async def save_script_to_sqlite(aweme_id: str, content: str) -> None:
    """保存口播稿到 sqlite。
    Args:
        aweme_id: 抖音视频 ID
        content: 口播稿文本
    """
    db = await get_db()
    now = int(time.time())
    await db.execute(
        """INSERT INTO script (aweme_id, content, char_count, create_time, last_modify_ts)
           VALUES (?,?,?,?,?)
           ON CONFLICT(aweme_id) DO UPDATE SET
           content=excluded.content, char_count=excluded.char_count, last_modify_ts=excluded.last_modify_ts""",
        (aweme_id, content, len(content), now, now)
    )
    await db.commit()


async def update_douyin_aweme(aweme_item: Dict) -> None:
    """保存抖音作品到 jsonl + sqlite。
    Args:
        aweme_item: 抖音作品原始详情
    """
    aweme_id = aweme_item.get("aweme_id")
    user_info = aweme_item.get("author", {})
    interact_info = aweme_item.get("statistics", {})
    save_content_item = {
        "aweme_id": aweme_id,
        "aweme_type": str(aweme_item.get("aweme_type")),
        "title": aweme_item.get("desc", ""),
        "desc": aweme_item.get("desc", ""),
        "create_time": aweme_item.get("create_time"),
        "creator_hash": anonymize_user_id(user_info.get("uid")),
        "nickname": mask_nickname(user_info.get("nickname")),
        "liked_count": str(interact_info.get("digg_count")),
        "collected_count": str(interact_info.get("collect_count")),
        "comment_count": str(interact_info.get("comment_count")),
        "share_count": str(interact_info.get("share_count")),
        "last_modify_ts": utils.get_current_timestamp(),
        "aweme_url": f"https://www.douyin.com/video/{aweme_id}",
        "cover_url": _extract_content_cover_url(aweme_item),
        "video_download_url": _extract_video_download_url(aweme_item),
        "music_download_url": _extract_music_download_url(aweme_item),
        "note_download_url": ",".join(_extract_note_image_list(aweme_item)),
        "source_keyword": source_keyword_var.get(),
    }
    utils.logger.info(f"[store.update_douyin_aweme] aweme id:{aweme_id}, title:{save_content_item.get('title')}")
    await _write_jsonl(save_content_item, "contents")
    try:
        await _save_aweme_to_sqlite(save_content_item)
    except Exception as e:
        utils.logger.error(f"[store.update_douyin_aweme] sqlite 写入失败: {e}")


async def batch_update_dy_aweme_comments(aweme_id: str, comments: List[Dict]) -> None:
    """批量保存评论。
    Args:
        aweme_id: 抖音作品 ID
        comments: 评论列表
    """
    if not comments:
        return
    for comment_item in comments:
        await update_dy_aweme_comment(aweme_id, comment_item)


async def update_dy_aweme_comment(aweme_id: str, comment_item: Dict) -> None:
    """保存单条评论到 jsonl + sqlite。
    Args:
        aweme_id: 抖音作品 ID
        comment_item: 评论原始数据
    """
    comment_aweme_id = comment_item.get("aweme_id")
    if aweme_id != comment_aweme_id:
        utils.logger.error(f"[store.update_dy_aweme_comment] comment_aweme_id: {comment_aweme_id} != aweme_id: {aweme_id}")
        return
    user_info = comment_item.get("user", {})
    comment_id = comment_item.get("cid")
    parent_comment_id = comment_item.get("reply_id", "0")
    save_comment_item = {
        "comment_id": comment_id,
        "create_time": comment_item.get("create_time"),
        "aweme_id": aweme_id,
        "content": comment_item.get("text"),
        "creator_hash": anonymize_user_id(user_info.get("uid")),
        "nickname": mask_nickname(user_info.get("nickname")),
        "sub_comment_count": str(comment_item.get("reply_comment_total", 0)),
        "like_count": (comment_item.get("digg_count") if comment_item.get("digg_count") else 0),
        "last_modify_ts": utils.get_current_timestamp(),
        "parent_comment_id": parent_comment_id,
        "pictures": ",".join(_extract_comment_image_list(comment_item)),
    }
    utils.logger.info(f"[store.update_dy_aweme_comment] comment: {comment_id}")
    await _write_jsonl(save_comment_item, "comments")
    try:
        await _save_comment_to_sqlite(save_comment_item)
    except Exception as e:
        utils.logger.error(f"[store.update_dy_aweme_comment] sqlite 写入失败: {e}")


async def save_creator(user_id: str, creator: Dict) -> None:
    """保存创作者信息到 creator 表(存在则更新)。
    Args:
        user_id: sec_user_id(用于日志,实际用 creator 内的 sec_uid)
        creator: 抖音 get_user_info 返回的完整用户信息 dict
    核心逻辑:
        - 从 creator 提取 sec_uid/nickname/avatar_url/signature
        - 用 anonymize_user_id(uid) 作为 creator_hash 主键
        - INSERT OR REPLACE, video_count/total_liked_count 由 migrate 聚合, 此处不动
    """
    if not creator:
        return
    try:
        db = await get_db()
        uid = creator.get("uid") or ""
        creator_hash = anonymize_user_id(uid) if uid else ""
        sec_uid = creator.get("sec_uid") or user_id or ""
        nickname = mask_nickname(creator.get("nickname") or "")
        # 头像: 优先 avatar_url, 回退 avatar_thumb.url_list[0]
        avatar_url = creator.get("avatar_url") or ""
        if not avatar_url:
            avatar_thumb = creator.get("avatar_thumb") or {}
            url_list = avatar_thumb.get("url_list") or []
            if url_list:
                avatar_url = url_list[0]
        signature = creator.get("signature") or ""
        now = int(time.time())
        await db.execute(
            """INSERT INTO creator (creator_hash, sec_user_id, nickname, avatar_url, signature,
               first_crawl_ts, last_crawl_ts)
               VALUES (?,?,?,?,?,?,?)
               ON CONFLICT(creator_hash) DO UPDATE SET
               sec_user_id=excluded.sec_user_id, nickname=excluded.nickname,
               avatar_url=excluded.avatar_url, signature=excluded.signature,
               last_crawl_ts=excluded.last_crawl_ts""",
            (creator_hash, sec_uid, nickname, avatar_url, signature, now, now),
        )
        await db.commit()
        utils.logger.info(f"[store.save_creator] creator_hash={creator_hash} sec_uid={sec_uid[:20]}...")
    except Exception as e:
        utils.logger.error(f"[store.save_creator] 写入失败: {e}")


async def update_dy_aweme_image(aweme_id, pic_content, extension_file_name) -> None:
    """保存抖音图文作品的图片。
    Args:
        aweme_id: 抖音作品 ID
        pic_content: 图片二进制
        extension_file_name: 文件名
    """
    await DouYinImage().store_image({"aweme_id": aweme_id, "pic_content": pic_content, "extension_file_name": extension_file_name})


async def update_dy_aweme_video(aweme_id, video_content, extension_file_name) -> None:
    """保存抖音短视频。
    Args:
        aweme_id: 抖音作品 ID
        video_content: 视频二进制
        extension_file_name: 文件名
    """
    await DouYinVideo().store_video({"aweme_id": aweme_id, "video_content": video_content, "extension_file_name": extension_file_name})
