# -*- coding: utf-8 -*-
# 文件名: utils.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 工具模块入口,聚合各工具模块并初始化日志
import argparse
import logging
import logging.handlers
import os

import config
from .crawler_util import *  # noqa: F401,F403
from .slider_util import *  # noqa: F401,F403
from .time_util import *  # noqa: F401,F403


def init_loging_config():
    """初始化日志,同时输出到控制台和文件。
    Returns:
        logging.Logger: 配置好的 logger
    """
    level = logging.INFO
    log_dir = getattr(config, "LOG_DIR", "./logs")
    os.makedirs(log_dir, exist_ok=True)
    fmt = "%(asctime)s %(name)s %(levelname)s (%(filename)s:%(lineno)d) - %(message)s"
    datefmt = '%Y-%m-%d %H:%M:%S'
    file_handler = logging.handlers.TimedRotatingFileHandler(
        filename=os.path.join(log_dir, "app.log"),
        when="midnight", backupCount=7, encoding="utf-8"
    )
    file_handler.setFormatter(logging.Formatter(fmt, datefmt))
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(fmt, datefmt))
    logging.basicConfig(level=level, handlers=[console_handler, file_handler])
    _logger = logging.getLogger("DouyinCrawler2Script")
    _logger.setLevel(level)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    return _logger


logger = init_loging_config()


def str2bool(v):
    """字符串转布尔值。"""
    if isinstance(v, bool):
        return v
    if v.lower() in ('yes', 'true', 't', 'y', '1'):
        return True
    elif v.lower() in ('no', 'false', 'f', 'n', '0'):
        return False
    else:
        raise argparse.ArgumentTypeError('Boolean value expected.')
