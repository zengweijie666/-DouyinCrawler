# -*- coding: utf-8 -*-
# 文件名: dy_config.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 抖音专属配置
from config import _get_int, _get_list

# 发布时间过滤
PUBLISH_TIME_TYPE = _get_int("PUBLISH_TIME_TYPE", 0)

# detail 模式: 视频 URL/ID 列表
# 支持格式: 完整URL / modal_id URL / 短链接 / 纯ID
DY_SPECIFIED_ID_LIST = _get_list("DY_SPECIFIED_ID_LIST", [])

# creator 模式: 创作者 URL/ID 列表
# 支持格式: 创作者主页URL / sec_user_id
DY_CREATOR_ID_LIST = _get_list("DY_CREATOR_ID_LIST", [])
