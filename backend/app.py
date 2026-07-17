# -*- coding: utf-8 -*-
# 文件名: app.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: FastAPI 应用入口(实例/CORS/lifespan/静态挂载/全局异常/健康检查)
"""
启动方式(项目根目录下):
    .venv\\Scripts\\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000

说明:
- 后端只读取 data/sqlite/douyin.db, 不修改 store/ 目录下任何抓取逻辑
- 静态文件挂载用于前端访问 /media/{aweme_id}/video.mp4 与 /scripts/{aweme_id}_script.txt
- routers 在 Task 3 注册, 此处预留位置
"""
import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

# 将项目根目录加入 sys.path, 保证 `from backend.db import ...` 与 `from store...` 均可导入
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from backend.db import close_db, get_db  # noqa: E402

# 静态目录路径(项目根目录下 data/media 与 data/scripts)
_MEDIA_DIR = os.path.join(_PROJECT_ROOT, "data", "media")
_SCRIPTS_DIR = os.path.join(_PROJECT_ROOT, "data", "scripts")
# 前端构建产物目录
_FRONTEND_DIST = os.path.join(_PROJECT_ROOT, "frontend", "dist")

# 日志配置: 同时输出到控制台
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("backend.app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI 生命周期钩子。
    Args:
        app: FastAPI 实例
    核心逻辑:
        - 启动时: 预初始化 db 连接(get_db 触发建表/迁移), 确保目录存在
        - 关闭时: close_db 释放连接
    Yields:
        无(控制权交给 FastAPI 主循环)
    """
    # 确保静态目录存在(挂载 StaticFiles 要求目录存在)
    os.makedirs(_MEDIA_DIR, exist_ok=True)
    os.makedirs(_SCRIPTS_DIR, exist_ok=True)
    # 预热数据库连接(触发 init_db)
    db = await get_db()
    logger.info("后端数据库已就绪: %s", db)
    yield
    # 关闭连接
    await close_db()
    logger.info("后端数据库连接已关闭")


app = FastAPI(
    title="抖音数据查看器 API",
    description="抖音数据查看器后端服务, 提供视频/博主/分类/搜索 API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS: 本地开发允许所有源
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 全局异常处理: 捕获未处理异常, 返回 500
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """全局未捕获异常处理。
    Args:
        request: FastAPI Request
        exc: 抛出的异常实例
    Returns:
        JSONResponse: status_code=500, body 含错误信息
    核心逻辑: 记录 ERROR 日志, 返回统一 JSON 结构, 避免堆栈泄漏到前端。
    """
    logger.exception("未捕获异常 path=%s: %s", request.url.path, exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "内部服务器错误", "error": str(exc)},
    )


# ===== 路由 =====

@app.get("/")
async def root():
    """根路由。有前端构建产物则返回 index.html,否则返回 JSON 状态。
    Returns:
        FileResponse 或 dict: 前端首页或 API 状态 JSON
    """
    index_path = os.path.join(_FRONTEND_DIST, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return {"status": "ok", "message": "抖音数据查看器 API"}


@app.get("/api/health")
async def health():
    """健康检查。
    Returns:
        dict: {"status": "healthy"}
    """
    return {"status": "healthy"}


# ===== 静态文件挂载 =====
# /media -> data/media(视频/封面), /scripts -> data/scripts(口播稿 txt)
# 注意: 必须放在路由注册之后, 但 StaticFiles 会优先匹配已注册的路由, 二者路径不冲突
app.mount("/media", StaticFiles(directory=_MEDIA_DIR), name="media")
app.mount("/scripts", StaticFiles(directory=_SCRIPTS_DIR), name="scripts")


# ===== Routers 注册(Task 3) =====
# 注意: prefix="/api", 各 router 内部路径不含 /api 前缀
from backend.routers import (  # noqa: E402
    categories,
    crawl,
    creators,
    export,
    favorites,
    search,
    stats,
    videos,
)

app.include_router(creators.router, prefix="/api", tags=["creators"])
app.include_router(videos.router, prefix="/api", tags=["videos"])
app.include_router(categories.router, prefix="/api", tags=["categories"])
app.include_router(search.router, prefix="/api", tags=["search"])
app.include_router(favorites.router, prefix="/api", tags=["favorites"])
app.include_router(stats.router, prefix="/api", tags=["stats"])
app.include_router(export.router, prefix="/api", tags=["export"])
app.include_router(crawl.router, prefix="/api", tags=["crawl"])


# ===== 前端 SPA 托管 =====
# /assets -> frontend/dist/assets(Vite 构建产物,静态文件高效托管)
_ASSETS_DIR = os.path.join(_FRONTEND_DIST, "assets")
if os.path.isdir(_ASSETS_DIR):
    app.mount("/assets", StaticFiles(directory=_ASSETS_DIR), name="assets")


@app.get("/{full_path:path}")
async def spa_fallback(full_path: str):
    """SPA 回退路由。
    Args:
        full_path: 请求路径(不含前导 /)
    Returns:
        FileResponse: dist 中对应静态文件或 index.html(SPA 回退)
    核心逻辑:
        - /api/* 未匹配的返回 404 JSON(避免 API 路径被 SPA 吞掉)
        - dist 中存在对应文件则返回该文件(favicon/vite.svg 等)
        - 其余返回 index.html(前端路由处理)
    """
    # API 路径未匹配,返回 JSON 404
    if full_path.startswith("api/"):
        return JSONResponse(status_code=404, content={"detail": "Not Found"})
    # 尝试返回 dist 中的静态文件
    candidate = os.path.join(_FRONTEND_DIST, full_path)
    if full_path and os.path.isfile(candidate):
        return FileResponse(candidate)
    # SPA 回退: 返回 index.html
    index_path = os.path.join(_FRONTEND_DIST, "index.html")
    if os.path.isfile(index_path):
        return FileResponse(index_path)
    return JSONResponse(status_code=404, content={"detail": "前端未构建,请先运行 cd frontend && npm run build"})
