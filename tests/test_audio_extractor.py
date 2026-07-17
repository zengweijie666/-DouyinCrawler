# -*- coding: utf-8 -*-
# 文件名: test_audio_extractor.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 音频提取单元测试
import os
import shutil
import pytest
import ffmpeg

from script.audio_extractor import extract_audio, _find_ffmpeg_binary


def _get_ffmpeg_bin():
    """获取 ffmpeg 二进制路径用于测试 fixture。优先 PATH,其次 imageio-ffmpeg。"""
    return _find_ffmpeg_binary()


@pytest.fixture
def sample_video(tmp_path):
    """
    生成 1 秒静音测试视频(含静音音轨)。
    出参: 视频文件路径字符串
    入参: tmp_path(pytest 内置)
    核心逻辑: 使用 ffmpeg lavfi 生成 anullsrc 静音源 + libx264 视频,封装为 mp4。
    """
    ffmpeg_bin = _get_ffmpeg_bin()
    if not ffmpeg_bin:
        pytest.skip("ffmpeg 不可用,跳过 sample_video fixture")

    video_path = str(tmp_path / "test.mp4")
    (
        ffmpeg
        .input("anullsrc=channel_layout=mono:sample_rate=16000",
               f="lavfi", t=1)
        .output(video_path, vcodec="libx264", acodec="aac", f="mp4",
                pix_fmt="yuv420p", s="320x240", r=25)
        .overwrite_output()
        .run(cmd=ffmpeg_bin, quiet=True, capture_stdout=True, capture_stderr=True)
    )
    return video_path


@pytest.mark.asyncio
async def test_extract_audio_creates_wav(sample_video, tmp_path):
    """
    测试提取音频生成 wav 文件。
    入参: sample_video fixture、tmp_path
    核心断言: 输出文件存在且后缀为 .wav
    """
    output_path = str(tmp_path / "out.wav")
    result = await extract_audio(sample_video, output_path)
    assert os.path.exists(result), f"输出文件不存在: {result}"
    assert result.endswith(".wav"), f"输出文件后缀错误: {result}"


@pytest.mark.asyncio
async def test_extract_audio_missing_ffmpeg(monkeypatch, sample_video, tmp_path):
    """
    测试 ffmpeg 缺失时抛 RuntimeError。
    入参: monkeypatch、sample_video、tmp_path
    核心断言: 当 _check_ffmpeg 返回 False 时抛 RuntimeError
    """
    import script.audio_extractor as ae
    monkeypatch.setattr(ae, "_check_ffmpeg", lambda: False)
    with pytest.raises(RuntimeError):
        await extract_audio(sample_video, str(tmp_path / "out.wav"))


@pytest.mark.asyncio
async def test_extract_audio_missing_video(tmp_path):
    """
    测试视频文件不存在时抛 RuntimeError。
    入参: tmp_path
    核心断言: 当 video_path 不存在时抛 RuntimeError
    """
    with pytest.raises(RuntimeError):
        await extract_audio(str(tmp_path / "nonexistent.mp4"),
                            str(tmp_path / "out.wav"))
