# -*- coding: utf-8 -*-
# 文件名: conftest.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: pytest 全局配置与 fixture,确保每个测试后清理 sqlite 连接。
import pytest


@pytest.fixture(autouse=True)
async def _close_db_after_test():
    """
    自动 fixture:每个测试运行后关闭 sqlite 连接。
    核心逻辑: yield 让测试执行,测试后调用 close_db() 防止 aiosqlite 后台线程阻塞进程退出。
    """
    yield
    try:
        from store.douyin_store import close_db
        await close_db()
    except Exception:
        pass
