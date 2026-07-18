# -*- coding: utf-8 -*-
# 文件名: base_config.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 基础配置,从环境变量加载
from config import _get_bool, _get_int, _get_str

# 平台(固定抖音)
PLATFORM = "dy"

# 抓取配置
CRAWLER_TYPE = _get_str("CRAWLER_TYPE", "detail")
KEYWORDS = _get_str("KEYWORDS", "")
LOGIN_TYPE = _get_str("LOGIN_TYPE", "qrcode")
COOKIES = _get_str("COOKIES", "")
HEADLESS = _get_bool("HEADLESS", False)
SAVE_LOGIN_STATE = _get_bool("SAVE_LOGIN_STATE", True)
START_PAGE = _get_int("START_PAGE", 1)

# 抓取控制
CRAWLER_MAX_NOTES_COUNT = _get_int("CRAWLER_MAX_NOTES_COUNT", 15)
MAX_CONCURRENCY_NUM = _get_int("MAX_CONCURRENCY_NUM", 1)
CRAWLER_MAX_SLEEP_SEC = _get_int("CRAWLER_MAX_SLEEP_SEC", 2)
ENABLE_GET_COMMENTS = _get_bool("ENABLE_GET_COMMENTS", True)
ENABLE_GET_SUB_COMMENTS = _get_bool("ENABLE_GET_SUB_COMMENTS", False)
ENABLE_GET_MEIDAS = _get_bool("ENABLE_GET_MEIDAS", True)
CRAWLER_MAX_COMMENTS_COUNT_SINGLENOTES = _get_int("CRAWLER_MAX_COMMENTS_COUNT_SINGLENOTES", 10)

# CDP 配置
ENABLE_CDP_MODE = _get_bool("ENABLE_CDP_MODE", True)
CDP_HEADLESS = _get_bool("CDP_HEADLESS", False)
CDP_DEBUG_PORT = _get_int("CDP_DEBUG_PORT", 9222)
CUSTOM_BROWSER_PATH = _get_str("CUSTOM_BROWSER_PATH", "")
BROWSER_LAUNCH_TIMEOUT = _get_int("BROWSER_LAUNCH_TIMEOUT", 60)
CDP_CONNECT_EXISTING = _get_bool("CDP_CONNECT_EXISTING", True)
AUTO_CLOSE_BROWSER = _get_bool("AUTO_CLOSE_BROWSER", True)

# 代理配置
ENABLE_IP_PROXY = _get_bool("ENABLE_IP_PROXY", False)
IP_PROXY_POOL_COUNT = _get_int("IP_PROXY_POOL_COUNT", 2)
IP_PROXY_PROVIDER_NAME = _get_str("IP_PROXY_PROVIDER_NAME", "kuaidaili")
STATIC_PROXY_URL = _get_str("STATIC_PROXY_URL", "")

# 存储配置
SAVE_DATA_OPTION = _get_str("SAVE_DATA_OPTION", "jsonl")
SAVE_DATA_PATH = _get_str("DATA_DIR", "./data")
DISABLE_SSL_VERIFY = _get_bool("DISABLE_SSL_VERIFY", False)

# 缓存类型(固定内存)
CACHE_TYPE_MEMORY = "memory"

# 浏览器用户数据目录
USER_DATA_DIR = "%s_user_data_dir"

# 路径配置
LOG_DIR = _get_str("LOG_DIR", "./logs")

# 口播稿配置
ENABLE_VIDEO_TO_SCRIPT = _get_bool("ENABLE_VIDEO_TO_SCRIPT", True)
WHISPER_MODEL = _get_str("WHISPER_MODEL", "small")
WHISPER_DEVICE = _get_str("WHISPER_DEVICE", "auto")
WHISPER_LANGUAGE = _get_str("WHISPER_LANGUAGE", "zh")
WHISPER_COMPUTE_TYPE = _get_str("WHISPER_COMPUTE_TYPE", "int8")
# Whisper 推理参数(可调: beam_size 越大越准但越慢; vad_filter 过滤静音段)
WHISPER_BEAM_SIZE = _get_int("WHISPER_BEAM_SIZE", 5)
WHISPER_VAD_FILTER = _get_bool("WHISPER_VAD_FILTER", True)
