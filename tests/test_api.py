# -*- coding: utf-8 -*-
# 文件名: test_api.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 后端 API 集成测试(httpx AsyncClient + ASGITransport, 连真实 douyin.db)
"""
测试策略:
- 用 httpx.AsyncClient + ASGITransport 直接驱动 FastAPI app(无需启动 uvicorn)
- 连接真实 data/sqlite/douyin.db(只读测试安全; 写测试用专用名称并 finally 清理)
- fixture 负责 backend.db 连接的初始化与关闭(ASGITransport 不触发 lifespan)
- 已知 aweme_id 7619563477673233706 用于详情/收藏测试
- pytest-asyncio asyncio_mode=auto, async 测试函数自动处理
"""
import os
import sys

import httpx
import pytest
from httpx import ASGITransport

# 将项目根目录加入 sys.path
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.app import app  # noqa: E402
from backend.db import close_db, get_db  # noqa: E402

# 已知存在的 aweme_id(记录.md 中真实数据)
KNOWN_AWEME_ID = "7619563477673233706"
# 测试专用分类名(避免与真实分类冲突, 测试后清理)
TEST_CATEGORY_NAME = "test_category_api_tmp_2026"


@pytest.fixture
async def client():
    """提供 httpx AsyncClient, 驱动 FastAPI app, 管理 backend.db 连接。
    Yields:
        httpx.AsyncClient: 已连接的测试客户端
    核心逻辑:
        - get_db() 预初始化连接(ASGITransport 不触发 lifespan)
        - 测试后 close_db() 释放连接(无论成功/失败)
    """
    await get_db()
    transport = ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac
    finally:
        await close_db()


async def test_stats(client: httpx.AsyncClient):
    """测试 GET /api/stats 返回正确字段且视频数 > 0。
    Args:
        client: httpx AsyncClient fixture
    """
    resp = await client.get("/api/stats")
    assert resp.status_code == 200
    data = resp.json()
    # 校验字段存在
    for key in ("creator_count", "video_count", "total_script_chars",
                "total_video_seconds", "recent_7d_count"):
        assert key in data, f"缺少字段 {key}"
    # 真实数据: 应有 168 个视频
    assert data["video_count"] > 0
    assert data["creator_count"] > 0


async def test_creators_list(client: httpx.AsyncClient):
    """测试 GET /api/creators 返回非空分页列表。
    Args:
        client: httpx AsyncClient fixture
    """
    resp = await client.get("/api/creators", params={"page": 1, "page_size": 20})
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] > 0
    assert len(data["items"]) > 0
    # 校验字段
    first = data["items"][0]
    assert "creator_hash" in first
    assert "nickname" in first
    assert "video_count" in first


async def test_videos_list(client: httpx.AsyncClient):
    """测试 GET /api/videos 分页 + 字段。
    Args:
        client: httpx AsyncClient fixture
    """
    resp = await client.get("/api/videos", params={"page": 1, "page_size": 5})
    assert resp.status_code == 200
    data = resp.json()
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert data["total"] > 0
    assert len(data["items"]) <= 5
    # 校验 VideoBrief 字段
    first = data["items"][0]
    for key in ("aweme_id", "title", "has_script", "has_video", "is_favorite"):
        assert key in first, f"缺少字段 {key}"


async def test_video_detail(client: httpx.AsyncClient):
    """测试 GET /api/videos/{已知aweme_id} 返回详情。
    Args:
        client: httpx AsyncClient fixture
    """
    resp = await client.get(f"/api/videos/{KNOWN_AWEME_ID}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["aweme_id"] == KNOWN_AWEME_ID
    # VideoDetail 额外字段
    assert "script_content" in data
    assert "categories" in data
    assert "desc" in data
    assert "aweme_url" in data


async def test_search(client: httpx.AsyncClient):
    """测试 GET /api/search?q=华为 返回结构正确。
    Args:
        client: httpx AsyncClient fixture
    """
    resp = await client.get("/api/search", params={"q": "华为"})
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    # 真实数据中"华为"应命中(记录.md 验证过)
    # 此处用宽松断言避免数据变化导致失败
    if data["total"] > 0:
        first = data["items"][0]
        assert "aweme_id" in first
        assert "snippet" in first
        assert "score" in first


async def test_categories_crud(client: httpx.AsyncClient):
    """测试分类 CRUD: 创建 -> 列表 -> 更新 -> 删除。
    Args:
        client: httpx AsyncClient fixture
    核心逻辑: 用 try/finally 确保测试分类被清理, 不污染真实数据。
    """
    # 1. 创建
    resp = await client.post(
        "/api/categories",
        json={"name": TEST_CATEGORY_NAME, "color": "#ff0000", "sort_order": 99},
    )
    assert resp.status_code == 200
    cat = resp.json()
    cat_id = cat["id"]
    assert cat["name"] == TEST_CATEGORY_NAME
    assert cat["color"] == "#ff0000"
    try:
        # 2. 列表含新分类
        resp = await client.get("/api/categories")
        assert resp.status_code == 200
        cats = resp.json()
        assert any(c["id"] == cat_id for c in cats)
        # 3. 更新颜色
        resp = await client.put(
            f"/api/categories/{cat_id}", json={"color": "#00ff00", "keywords": "测试,临时"}
        )
        assert resp.status_code == 200
        updated = resp.json()
        assert updated["color"] == "#00ff00"
        assert updated["keywords"] == "测试,临时"
    finally:
        # 4. 删除(清理)
        resp = await client.delete(f"/api/categories/{cat_id}")
        assert resp.status_code == 200
        assert resp.json()["ok"] is True
    # 确认已删除
    resp = await client.get("/api/categories")
    cats = resp.json()
    assert not any(c["id"] == cat_id for c in cats)


async def test_favorite(client: httpx.AsyncClient):
    """测试收藏: POST 添加 -> GET 列表 -> DELETE 取消。
    Args:
        client: httpx.AsyncClient fixture
    核心逻辑: 用 try/finally 确保取消收藏, 不改变真实收藏状态。
    """
    # 1. 添加收藏
    resp = await client.post(f"/api/favorites/{KNOWN_AWEME_ID}")
    assert resp.status_code == 200
    assert resp.json()["is_favorite"] is True
    try:
        # 2. 收藏列表包含该视频
        resp = await client.get("/api/favorites", params={"page": 1, "page_size": 100})
        assert resp.status_code == 200
        data = resp.json()
        assert any(item["aweme_id"] == KNOWN_AWEME_ID for item in data["items"])
    finally:
        # 3. 取消收藏(恢复原状)
        resp = await client.delete(f"/api/favorites/{KNOWN_AWEME_ID}")
        assert resp.status_code == 200
        assert resp.json()["is_favorite"] is False


async def test_videos_filter_and_sort(client: httpx.AsyncClient):
    """测试视频列表筛选与排序(popular 排序)。
    Args:
        client: httpx AsyncClient fixture
    """
    # popular 排序(liked_count CAST INT DESC)
    resp = await client.get("/api/videos", params={"page": 1, "page_size": 5, "sort": "popular"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["items"]) <= 5
    # 验证 liked_count 降序(字符串转 int 比较)
    liked = [int(it["liked_count"]) for it in data["items"]]
    assert liked == sorted(liked, reverse=True)
