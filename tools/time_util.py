# -*- coding: utf-8 -*-
# 文件名: time_util.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 时间工具函数
import time
from datetime import datetime, timedelta, timezone


def get_current_timestamp() -> int:
    """获取当前时间戳(13 位毫秒)。
    Returns:
        int: 毫秒级时间戳
    """
    return int(time.time() * 1000)


def get_current_time() -> str:
    """获取当前时间字符串 '2023-12-02 13:01:23'。"""
    return time.strftime('%Y-%m-%d %X', time.localtime())


def get_current_time_hour() -> str:
    """获取当前时间(含小时)'2023-12-02-13'。"""
    return time.strftime('%Y-%m-%d-%H', time.localtime())


def get_current_date() -> str:
    """获取当前日期 '2023-12-02'。"""
    return time.strftime('%Y-%m-%d', time.localtime())


def get_time_str_from_unix_time(unixtime):
    """Unix 时间戳转时间字符串。"""
    if int(unixtime) > 1000000000000:
        unixtime = int(unixtime) / 1000
    return time.strftime('%Y-%m-%d %X', time.localtime(unixtime))


def get_date_str_from_unix_time(unixtime):
    """Unix 时间戳转日期字符串。"""
    if int(unixtime) > 1000000000000:
        unixtime = int(unixtime) / 1000
    return time.strftime('%Y-%m-%d', time.localtime(unixtime))


def get_unix_time_from_time_str(time_str):
    """时间字符串转 Unix 时间戳(秒)。"""
    try:
        format_str = "%Y-%m-%d %H:%M:%S"
        tm_object = time.strptime(str(time_str), format_str)
        return int(time.mktime(tm_object))
    except Exception:
        return 0


def get_unix_timestamp():
    """获取当前 Unix 时间戳(秒)。"""
    return int(time.time())


def rfc2822_to_china_datetime(rfc2822_time):
    """RFC2822 时间转中国时区 datetime。"""
    rfc2822_format = "%a %b %d %H:%M:%S %z %Y"
    dt_object = datetime.strptime(rfc2822_time, rfc2822_format)
    dt_object_china = dt_object.astimezone(timezone(timedelta(hours=8)))
    return dt_object_china


def rfc2822_to_timestamp(rfc2822_time):
    """RFC2822 时间转 Unix 时间戳。"""
    rfc2822_format = "%a %b %d %H:%M:%S %z %Y"
    dt_object = datetime.strptime(rfc2822_time, rfc2822_format)
    dt_utc = dt_object.replace(tzinfo=timezone.utc)
    return int(dt_utc.timestamp())
