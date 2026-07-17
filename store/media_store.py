# -*- coding: utf-8 -*-
# 文件名: media_store.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音媒体(图片/视频)本地存储
import pathlib
from typing import Dict

import aiofiles

from base.base_crawler import AbstractStoreImage, AbstractStoreVideo
from tools import utils
import config


class DouYinImage(AbstractStoreImage):
    """抖音图文作品图片存储。"""

    def __init__(self):
        """初始化图片存储路径。"""
        self.image_store_path = f"{config.SAVE_DATA_PATH}/media"

    async def store_image(self, image_content_item: Dict) -> None:
        """存储图片。
        Args:
            image_content_item: 含 aweme_id/pic_content/extension_file_name
        """
        await self.save_image(
            image_content_item.get("aweme_id"),
            image_content_item.get("pic_content"),
            image_content_item.get("extension_file_name"),
        )

    async def save_image(self, aweme_id: str, pic_content: bytes, extension_file_name: str) -> None:
        """保存图片到 data/media/{aweme_id}/{extension_file_name}。
        Args:
            aweme_id: 抖音作品 ID
            pic_content: 图片二进制
            extension_file_name: 文件名
        """
        save_dir = f"{self.image_store_path}/{aweme_id}"
        pathlib.Path(save_dir).mkdir(parents=True, exist_ok=True)
        save_file_name = f"{save_dir}/{extension_file_name}"
        async with aiofiles.open(save_file_name, "wb") as f:
            await f.write(pic_content)
        utils.logger.info(f"[DouYinImage.save_image] save image {save_file_name} success")


class DouYinVideo(AbstractStoreVideo):
    """抖音短视频存储。"""

    def __init__(self):
        """初始化视频存储路径。"""
        self.video_store_path = f"{config.SAVE_DATA_PATH}/media"

    async def store_video(self, video_content_item: Dict) -> None:
        """存储视频。
        Args:
            video_content_item: 含 aweme_id/video_content/extension_file_name
        """
        await self.save_video(
            video_content_item.get("aweme_id"),
            video_content_item.get("video_content"),
            video_content_item.get("extension_file_name"),
        )

    async def save_video(self, aweme_id: str, video_content: bytes, extension_file_name: str) -> None:
        """保存视频到 data/media/{aweme_id}/{extension_file_name}。
        Args:
            aweme_id: 抖音作品 ID
            video_content: 视频二进制
            extension_file_name: 文件名
        """
        save_dir = f"{self.video_store_path}/{aweme_id}"
        pathlib.Path(save_dir).mkdir(parents=True, exist_ok=True)
        save_file_name = f"{save_dir}/{extension_file_name}"
        async with aiofiles.open(save_file_name, "wb") as f:
            await f.write(video_content)
        utils.logger.info(f"[DouYinVideo.save_video] save video {save_file_name} success")


def get_video_path(aweme_id: str) -> str:
    """获取已下载视频的路径。
    Args:
        aweme_id: 抖音作品 ID
    Returns:
        视频文件路径
    """
    return f"{config.SAVE_DATA_PATH}/media/{aweme_id}/video.mp4"
