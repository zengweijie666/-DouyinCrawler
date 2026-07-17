# -*- coding: utf-8 -*-
# 文件名: test_transcriber.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 语音识别单元测试
import struct
import wave
import pytest

from script.transcriber import transcribe, Segment


def _generate_silent_wav(path: str, duration_sec: float = 1.0):
    """
    生成指定时长的静音 wav 文件(16kHz mono PCM16)。
    入参: path 输出路径,duration_sec 时长(秒)
    核心逻辑: 用 Python 标准 wave + struct 写入零值采样。
    """
    sample_rate = 16000
    num_samples = int(sample_rate * duration_sec)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(struct.pack("<" + "h" * num_samples, *([0] * num_samples)))


@pytest.mark.asyncio
async def test_transcribe_returns_segments(tmp_path):
    """
    测试静音音频识别返回 segments 列表(可能为空但应是 list)。
    入参: tmp_path
    核心断言: 返回值是 list
    """
    audio_path = str(tmp_path / "silent.wav")
    _generate_silent_wav(audio_path, 1.0)
    segments = await transcribe(audio_path, model_size="tiny", language="zh")
    assert isinstance(segments, list)


def test_segment_dataclass():
    """
    测试 Segment 数据类字段。
    核心断言: start/end/text 字段正确赋值
    """
    seg = Segment(start=0.0, end=1.0, text="测试")
    assert seg.start == 0.0
    assert seg.end == 1.0
    assert seg.text == "测试"
