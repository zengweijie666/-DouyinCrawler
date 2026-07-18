# -*- coding: utf-8 -*-
# 文件名: main.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 项目主入口,调度抖音抓取 + 视频转口播稿。
#          流程: 1) 抓取抖音视频 2) 遍历已下载视频提取音频 3) faster-whisper 识别 4) 输出纯文字逐字稿。
import sys
import io
import os
import asyncio
from typing import Optional

# 强制 UTF-8 输出,防止 Windows 终端中文报错
if sys.stdout and hasattr(sys.stdout, "buffer"):
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
if sys.stderr and hasattr(sys.stderr, "buffer"):
    if sys.stderr.encoding and sys.stderr.encoding.lower() != "utf-8":
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

import config
from crawler import DouYinCrawler
from tools import utils
from store.douyin_store import close_db

crawler: Optional[DouYinCrawler] = None


async def _generate_scripts_for_downloaded_videos() -> None:
    """
    遍历已下载视频,生成口播稿。
    入参: 无(从 config.SAVE_DATA_PATH/media 读取)
    出参: 无
    核心逻辑:
        1. 校验 ENABLE_VIDEO_TO_SCRIPT 与 ENABLE_GET_MEIDAS 开关;
        2. 校验 ffmpeg 可用性;
        3. 遍历 media/{aweme_id}/video.mp4,跳过已生成的;
        4. extract_audio → transcribe → write_script,删除中间音频。
    """
    if not config.ENABLE_VIDEO_TO_SCRIPT:
        return
    if not config.ENABLE_GET_MEIDAS:
        utils.logger.warning("[Main] ENABLE_VIDEO_TO_SCRIPT 开启但 ENABLE_GET_MEIDAS 关闭,无视频可转")
        return

    # 检测 ffmpeg
    from script.audio_extractor import _check_ffmpeg
    if not _check_ffmpeg():
        utils.logger.error("[Main] ffmpeg 未安装,跳过口播稿生成")
        return

    from script.audio_extractor import extract_audio
    from script.transcriber import transcribe
    from script.script_writer import write_script

    media_dir = os.path.join(config.SAVE_DATA_PATH, "media")
    scripts_dir = os.path.join(config.SAVE_DATA_PATH, "scripts")
    os.makedirs(scripts_dir, exist_ok=True)

    if not os.path.isdir(media_dir):
        utils.logger.info(f"[Main] 媒体目录不存在: {media_dir},跳过口播稿生成")
        return

    # 遍历每个 aweme_id 目录下的 video.mp4
    processed = 0
    for aweme_dir in os.listdir(media_dir):
        video_path = os.path.join(media_dir, aweme_dir, "video.mp4")
        if not os.path.exists(video_path):
            continue
        script_path = os.path.join(scripts_dir, f"{aweme_dir}_script.txt")
        if os.path.exists(script_path):
            utils.logger.info(f"[Main] 口播稿已存在,跳过: {aweme_dir}")
            continue
        try:
            utils.logger.info(f"[Main] 开始处理视频: {aweme_dir}")
            audio_path = os.path.join(media_dir, aweme_dir, "audio.wav")
            await extract_audio(video_path, audio_path)
            segments = await transcribe(
                audio_path,
                model_size=config.WHISPER_MODEL,
                language=config.WHISPER_LANGUAGE,
                device=config.WHISPER_DEVICE,
                compute_type=config.WHISPER_COMPUTE_TYPE,
            )
            await write_script(aweme_dir, segments, scripts_dir)
            # 删除中间音频文件
            if os.path.exists(audio_path):
                os.remove(audio_path)
            processed += 1
        except Exception as e:
            # logger.exception 记录完整堆栈, 便于排查转写失败原因
            utils.logger.exception(f"[Main] 视频 {aweme_dir} 转口播稿失败: {e}")
            continue

    utils.logger.info(f"[Main] 口播稿生成完成,共处理 {processed} 个视频")


async def main() -> None:
    """
    主流程:抓取 → 转口播稿。
    入参: 无
    出参: 无
    核心逻辑:实例化 DouYinCrawler → 启动抓取 → 生成口播稿 → 关闭数据库。
    """
    global crawler
    crawler = DouYinCrawler()
    await crawler.start()

    # 抓取完成后生成口播稿
    await _generate_scripts_for_downloaded_videos()

    # 关闭数据库
    await close_db()
    utils.logger.info("[Main] 全部流程完成")


async def async_cleanup() -> None:
    """
    清理资源:关闭浏览器 + 数据库。
    入参: 无
    出参: 无
    核心逻辑:优先调用 CDP cleanup(若存在),否则关闭 browser_context;最后关闭数据库。
    异常处理:用 logger.exception 记录完整堆栈, 忽略"closed/disconnected"这类正常关闭错误。
    """
    global crawler
    if crawler:
        if getattr(crawler, "cdp_manager", None):
            try:
                await crawler.cdp_manager.cleanup(force=True)
            except Exception as e:
                error_msg = str(e).lower()
                if "closed" not in error_msg and "disconnected" not in error_msg:
                    utils.logger.exception(f"[Main] CDP 清理错误: {e}")
        elif getattr(crawler, "browser_context", None):
            try:
                await crawler.browser_context.close()
            except Exception as e:
                error_msg = str(e).lower()
                if "closed" not in error_msg and "disconnected" not in error_msg:
                    utils.logger.exception(f"[Main] 浏览器关闭错误: {e}")
    await close_db()


if __name__ == "__main__":
    # 设置 HF 镜像与禁用 xet,加速模型下载
    os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

    from tools.app_runner import run
    run(main, async_cleanup, cleanup_timeout_seconds=15.0)
