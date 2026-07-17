# -*- coding: utf-8 -*-
# 文件名: audio_extractor.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 使用 ffmpeg 从视频提取音频(wav, 16kHz, mono, PCM 16-bit)。
#          优先使用系统 ffmpeg;若不可用则回退到 imageio-ffmpeg 自带二进制。
import os
import shutil
import asyncio
from typing import Optional

import ffmpeg

from tools import utils


def _find_ffmpeg_binary() -> Optional[str]:
    """
    查找 ffmpeg 可执行文件路径。
    出参: ffmpeg 路径字符串;未找到返回 None
    核心逻辑:
        1. 先查 PATH 中的 ffmpeg;
        2. 再回退到 imageio-ffmpeg 包提供的二进制。
    """
    # 1. PATH 中的 ffmpeg
    path = shutil.which("ffmpeg")
    if path:
        return path

    # 2. 回退到 imageio-ffmpeg
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:
        utils.logger.warning(f"[audio_extractor] imageio-ffmpeg 不可用: {e}")
        return None


def _check_ffmpeg() -> bool:
    """
    检测 ffmpeg 是否可用(系统 PATH 或 imageio-ffmpeg)。
    出参: True 如果 ffmpeg 可用
    """
    return _find_ffmpeg_binary() is not None


async def extract_audio(video_path: str, output_path: str) -> str:
    """
    从视频提取音频为 wav(16kHz, mono, PCM 16-bit)。
    入参:
        video_path: 输入视频文件路径
        output_path: 输出 wav 文件路径
    出参:
        输出 wav 文件路径
    Raises:
        RuntimeError: ffmpeg 不可用或视频文件不存在
    核心逻辑:
        1. 校验 ffmpeg 与视频文件;
        2. 构造 ffmpeg 命令(ac=1, ar=16000, pcm_s16le);
        3. 在线程池中执行避免阻塞事件循环。
    """
    if not _check_ffmpeg():
        raise RuntimeError("ffmpeg 未安装或不在 PATH 中,且 imageio-ffmpeg 不可用,请先安装 ffmpeg")
    if not os.path.exists(video_path):
        raise RuntimeError(f"视频文件不存在: {video_path}")

    ffmpeg_bin = _find_ffmpeg_binary()

    # 确保输出目录存在
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    def _do_extract():
        """同步执行 ffmpeg 提取。"""
        try:
            (
                ffmpeg
                .input(video_path)
                .output(
                    output_path,
                    ac=1,                # 单声道
                    ar=16000,            # 16kHz
                    acodec="pcm_s16le",  # PCM 16-bit
                    f="wav",
                )
                .overwrite_output()
                .run(cmd=ffmpeg_bin, quiet=True,
                     capture_stdout=True, capture_stderr=True)
            )
        except ffmpeg.Error as e:
            stderr = e.stderr.decode('utf-8', errors='replace') if e.stderr else str(e)
            raise RuntimeError(f"ffmpeg 提取音频失败: {stderr}")
        except FileNotFoundError as e:
            raise RuntimeError(f"ffmpeg 可执行文件不存在: {e}")

    # 在线程池执行避免阻塞事件循环
    await asyncio.to_thread(_do_extract)
    utils.logger.info(f"[audio_extractor] 提取音频成功: {output_path}")
    return output_path
