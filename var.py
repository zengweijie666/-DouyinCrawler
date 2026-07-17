# -*- coding: utf-8 -*-
# 文件名: var.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 全局 ContextVar,用于跨协程传递请求上下文
from contextvars import ContextVar
from typing import List
from asyncio.tasks import Task

request_keyword_var: ContextVar[str] = ContextVar("request_keyword", default="")
crawler_type_var: ContextVar[str] = ContextVar("crawler_type", default="")
comment_tasks_var: ContextVar[List[Task]] = ContextVar("comment_tasks", default=[])
source_keyword_var: ContextVar[str] = ContextVar("source_keyword", default="")
