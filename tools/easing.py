# -*- coding: utf-8 -*-
# 文件名: easing.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 缓动函数,用于滑块验证码轨迹生成
import math
from typing import List, Tuple

import numpy as np


def ease_in_quad(x):
    """二次方缓入。"""
    return x * x


def ease_out_quad(x):
    """二次方缓出。"""
    return 1 - (1 - x) * (1 - x)


def ease_out_quart(x):
    """四次方缓出。"""
    return 1 - pow(1 - x, 4)


def ease_out_expo(x):
    """指数缓出。"""
    if x == 1:
        return 1
    else:
        return 1 - pow(2, -10 * x)


def ease_out_bounce(x):
    """弹跳缓出。"""
    n1 = 7.5625
    d1 = 2.75
    if x < 1 / d1:
        return n1 * x * x
    elif x < 2 / d1:
        x -= 1.5 / d1
        return n1 * x * x + 0.75
    elif x < 2.5 / d1:
        x -= 2.25 / d1
        return n1 * x * x + 0.9375
    else:
        x -= 2.625 / d1
        return n1 * x * x + 0.984375


def ease_out_elastic(x):
    """弹性缓出。"""
    if x == 0:
        return 0
    elif x == 1:
        return 1
    else:
        c4 = (2 * math.pi) / 3
        return pow(2, -10 * x) * math.sin((x * 10 - 0.75) * c4) + 1


def get_tracks(distance, seconds, ease_func) -> Tuple[List[int], List[int]]:
    """生成滑块移动轨迹。
    Args:
        distance: 移动总距离
        seconds: 总时长(秒)
        ease_func: 缓动函数名
    Returns:
        (offsets, tracks) 偏移列表与每步移动距离列表
    """
    tracks = [0]
    offsets = [0]
    for t in np.arange(0.0, seconds, 0.1):
        ease = globals()[ease_func]
        offset = round(ease(t / seconds) * distance)
        tracks.append(offset - offsets[-1])
        offsets.append(offset)
    return offsets, tracks
