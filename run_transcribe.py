# -*- coding: utf-8 -*-
# 文件名: run_transcribe.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 仅运行口播稿转写流程(跳过抓取)。
#          复用 main.py 的 _generate_scripts_for_downloaded_videos 逻辑,
#          遍历 data/media/ 下所有未生成口播稿的视频, 逐个转写。
#          支持断点续跑(已生成的会跳过)。
"""
启动方式:
    .venv\\Scripts\\python.exe run_transcribe.py
"""
import asyncio
import os

# 设置 HF 镜像与禁用 xet, 加速模型下载
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

# import main 模块(不执行 main(), 仅复用其 _generate_scripts_for_downloaded_videos 函数)
import main


async def _run() -> None:
    """
    运行口播稿转写。
    入参: 无
    出参: 无
    核心逻辑: 调用 main._generate_scripts_for_downloaded_videos(),
             遍历 media 目录所有未转写的视频。
    """
    print("=" * 60)
    print("[run_transcribe] 开始口播稿转写(仅转写, 跳过抓取)")
    print("[run_transcribe] 模型:", os.environ.get("WHISPER_MODEL", "small"))
    print("=" * 60)
    await main._generate_scripts_for_downloaded_videos()
    # 关闭数据库连接
    from store.douyin_store import close_db
    await close_db()
    print("[run_transcribe] 全部转写流程完成")


if __name__ == "__main__":
    asyncio.run(_run())
