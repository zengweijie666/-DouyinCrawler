# -*- coding: utf-8 -*-
# 文件名: transcriber.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 使用 faster-whisper 进行语音识别,返回带时间戳的 Segment 列表。
#          模型按 (model_size, device, compute_type) 单例缓存,避免重复加载。
import asyncio
from dataclasses import dataclass
from typing import List, Optional

import config
from tools import utils

# 模型单例缓存(按 model_size+device+compute_type 缓存)
_model_cache = {}


@dataclass
class Segment:
    """
    识别片段数据类。

    Attributes:
        start: 开始时间(秒)
        end: 结束时间(秒)
        text: 识别文本
    """
    start: float
    end: float
    text: str


def _resolve_device(device: str) -> str:
    """
    解析设备字符串,auto 时自动探测 CUDA 可用性。
    入参: device 原始字符串(auto/cpu/cuda)
    出参: 实际设备字符串
    核心逻辑: auto 时尝试 import torch 检测 CUDA,失败回退 cpu。
    """
    if device != "auto":
        return device
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def _get_model(model_size: str, device: str, compute_type: str):
    """
    获取或加载 faster-whisper 模型(单例缓存)。
    入参:
        model_size: 模型大小 tiny|base|small|medium|large-v3
        device: 设备 auto|cpu|cuda
        compute_type: 计算类型 int8|float16|float32
    出参: WhisperModel 实例
    核心逻辑: 按 (model_size, device, compute_type) 缓存模型,首次调用时加载。
    """
    actual_device = _resolve_device(device)
    cache_key = f"{model_size}_{actual_device}_{compute_type}"
    if cache_key not in _model_cache:
        from faster_whisper import WhisperModel
        utils.logger.info(
            f"[transcriber] 加载模型 {model_size} on {actual_device} ({compute_type})"
        )
        _model_cache[cache_key] = WhisperModel(
            model_size, device=actual_device, compute_type=compute_type
        )
    return _model_cache[cache_key]


async def transcribe(
    audio_path: str,
    model_size: str = "small",
    language: str = "zh",
    device: str = "auto",
    compute_type: str = "int8",
) -> List[Segment]:
    """
    异步识别音频文件。
    入参:
        audio_path: wav 音频文件路径
        model_size: 模型大小(tiny/base/small/medium/large-v3)
        language: 语言代码(zh/en/...)
        device: 设备(auto/cpu/cuda)
        compute_type: 计算类型(int8/float16/float32)
    出参: Segment 列表
    核心逻辑:
        1. 获取(或加载)WhisperModel 单例;
        2. 在线程池中执行 model.transcribe 避免阻塞事件循环;
        3. 将生成器转换为 Segment dataclass 列表。
    """
    def _do_transcribe():
        """同步执行识别。"""
        model = _get_model(model_size, device, compute_type)
        segments_gen, info = model.transcribe(
            audio_path,
            language=language,
            beam_size=config.WHISPER_BEAM_SIZE,
            vad_filter=config.WHISPER_VAD_FILTER,
        )
        segments = []
        for seg in segments_gen:
            segments.append(Segment(
                start=seg.start, end=seg.end, text=seg.text.strip()
            ))
        return segments

    segments = await asyncio.to_thread(_do_transcribe)
    total_end = segments[-1].end if segments else 0.0
    utils.logger.info(
        f"[transcriber] 识别完成,共 {len(segments)} 段,总时长 {total_end:.1f}s"
    )
    return segments
