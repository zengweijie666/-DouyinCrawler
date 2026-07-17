# -*- coding: utf-8 -*-
# 文件名: models.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音 Pydantic 数据模型
from pydantic import BaseModel, Field


class VideoUrlInfo(BaseModel):
    """抖音视频 URL 信息。"""
    aweme_id: str = Field(title="aweme id (视频 ID)")
    url_type: str = Field(default="normal", title="URL 类型: normal, short, modal")


class CreatorUrlInfo(BaseModel):
    """抖音创作者 URL 信息。"""
    sec_user_id: str = Field(title="sec_user_id (创作者 ID)")
