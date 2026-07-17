# -*- coding: utf-8 -*-
# 文件名: schemas.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: Pydantic v2 响应模型定义(博主/视频/分类/统计/搜索)
"""
所有响应模型统一在此定义, 供 routers 序列化使用。
注意:
- aweme 表的 liked_count/collected_count/comment_count/share_count 是 TEXT,
  在 VideoBrief 中 liked_count 保留为 str(显示用); 统计时再 CAST 为 int。
- has_script/has_video/is_favorite 由 router 根据子查询或文件存在性推断后填入。
"""
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field


class Creator(BaseModel):
    """博主信息响应模型。"""
    model_config = ConfigDict(from_attributes=True)

    creator_hash: str = Field(..., description="博主匿名哈希")
    sec_user_id: str = Field("", description="抖音 sec_user_id(可空)")
    nickname: str = Field("", description="博主昵称(已脱敏)")
    avatar_url: str = Field("", description="头像 URL")
    signature: str = Field("", description="个性签名")
    video_count: int = Field(0, description="视频数")
    total_liked_count: int = Field(0, description="总点赞数")
    first_crawl_ts: int = Field(0, description="首次抓取时间戳(秒)")
    last_crawl_ts: int = Field(0, description="最近抓取时间戳(秒)")


class VideoBrief(BaseModel):
    """视频摘要(列表页用)。"""
    model_config = ConfigDict(from_attributes=True)

    aweme_id: str = Field(..., description="视频 ID")
    title: str = Field("", description="标题")
    cover_url: str = Field("", description="封面 URL(在线或本地)")
    creator_hash: str = Field("", description="博主哈希")
    nickname: str = Field("", description="博主昵称")
    liked_count: str = Field("0", description="点赞数(原始字符串, 显示用)")
    create_time: int = Field(0, description="视频发布时间戳(秒)")
    has_script: bool = Field(False, description="是否已有口播稿")
    has_video: bool = Field(False, description="本地是否已下载视频文件")
    is_favorite: bool = Field(False, description="是否已收藏")


class VideoDetail(VideoBrief):
    """视频详情(详情页用, 含口播稿与分类)。"""
    desc: str = Field("", description="视频描述(正文)")
    collected_count: str = Field("0", description="收藏数")
    comment_count: str = Field("0", description="评论数")
    share_count: str = Field("0", description="分享数")
    aweme_url: str = Field("", description="原视频 URL")
    script_content: Optional[str] = Field(None, description="口播稿全文(无则为 None)")
    categories: List[str] = Field(default_factory=list, description="所属分类名称列表")


class Category(BaseModel):
    """分类响应模型(含该分类下的视频数)。"""
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="分类 ID")
    name: str = Field(..., description="分类名称")
    color: str = Field("#6b7280", description="分类颜色(HEX)")
    sort_order: int = Field(0, description="排序权重(小在前)")
    keywords: Optional[str] = Field(None, description="自动归类关键词(逗号分隔)")
    video_count: int = Field(0, description="该分类下视频数")


class Stats(BaseModel):
    """全局统计响应模型(首页仪表盘用)。"""
    creator_count: int = Field(0, description="博主总数")
    video_count: int = Field(0, description="视频总数")
    total_script_chars: int = Field(0, description="全部口播稿总字数")
    total_video_seconds: int = Field(0, description="全部视频总时长(秒, 暂估算或留 0)")
    recent_7d_count: int = Field(0, description="近 7 天新增视频数")


class SearchResult(BaseModel):
    """单条搜索结果(全文检索)。"""
    model_config = ConfigDict(from_attributes=True)

    aweme_id: str = Field(..., description="视频 ID")
    title: str = Field("", description="标题")
    snippet: str = Field("", description="高亮片段(已包裹 <mark> 标签)")
    creator_hash: str = Field("", description="博主哈希")
    nickname: str = Field("", description="博主昵称")
    score: float = Field(0.0, description="BM25 相关性得分")


# 泛型分页响应
T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """分页响应泛型模型。
    用法: PaginatedResponse[VideoBrief](items=[...], total=100, page=1, page_size=20)
    """
    items: List[T] = Field(default_factory=list, description="当前页数据")
    total: int = Field(0, description="总条数")
    page: int = Field(1, description="当前页码(从 1 开始)")
    page_size: int = Field(20, description="每页条数")
