# -*- coding: utf-8 -*-
# 文件名: crawl.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抓取任务路由(前端触发博主抓取 / 状态查询 / 任务列表)
"""
路由前缀由 app.include_router(prefix="/api") 注入, 此处路径不含 /api。
- POST /crawl/creator            触发博主抓取(body: {url}, 返回 task_id 等)
- GET  /crawl/status/{task_id}   查询任务状态与已抓取视频数(基线差值法)
- GET  /crawl/tasks              近期任务列表(按 started_at 降序)

错误约定:
- 400: URL 无法解析为 sec_user_id(ValueError)
- 404: 任务不存在(KeyError)
- 409: 已有抓取任务运行中, 并发冲突(RuntimeError)
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.crawl_manager import crawl_manager

router = APIRouter()


class CrawlRequest(BaseModel):
    """抓取请求体。

    Attributes:
        url: 抖音博主主页链接或 sec_user_id
    """
    url: str


@router.post("/crawl/creator")
async def crawl_creator(req: CrawlRequest):
    """触发博主抓取(启动子进程)。

    Args:
        req: CrawlRequest, body 含 url 字段
    Returns:
        dict: 任务元数据(task_id/url/sec_user_id/status/started_at/baseline_count/pid 等)
    Raises:
        HTTPException(400): URL 无法解析为 sec_user_id
        HTTPException(409): 已有抓取任务运行中(并发限制)
    核心逻辑:
        - 调 crawl_manager.start_crawl(url) 启动子进程
        - ValueError(URL 解析失败)转 400, RuntimeError(并发冲突)转 409
    """
    try:
        task = await crawl_manager.start_crawl(req.url)
        return task
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/crawl/status/{task_id}")
async def crawl_status(task_id: str):
    """查询任务状态与已抓取视频数。

    Args:
        task_id: 任务 ID(path 参数)
    Returns:
        dict: {task_id, url, sec_user_id, status, started_at, finished_at,
               baseline_count, pid, error, crawled_count}
    Raises:
        HTTPException(404): 任务不存在
    核心逻辑:
        - 调 crawl_manager.get_status(task_id)
        - KeyError(任务不存在)转 404
    """
    try:
        return await crawl_manager.get_status(task_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="任务不存在")


@router.get("/crawl/tasks")
async def crawl_tasks():
    """返回近期任务列表(按 started_at 降序)。

    Returns:
        list[dict]: 任务元数据列表, 默认 20 条
    核心逻辑:
        - 调 crawl_manager.list_tasks(limit=20)
    """
    return crawl_manager.list_tasks()
