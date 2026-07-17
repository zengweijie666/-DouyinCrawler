# -*- coding: utf-8 -*-
# 文件名: script_writer.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 将识别片段拼接为纯文字逐字稿,输出 txt 文件并同步到 sqlite。
import os
from typing import List

import aiofiles

from tools import utils
from .transcriber import Segment


async def write_script(aweme_id: str, segments: List[Segment], output_dir: str) -> str:
    """
    将识别片段拼接为纯文字逐字稿,写入 txt 并同步到 sqlite。
    入参:
        aweme_id: 抖音视频 ID
        segments: 识别片段列表(Segment dataclass)
        output_dir: 输出目录
    出参:
        口播稿文件路径
    核心逻辑:
        1. 创建输出目录(若不存在);
        2. 将非空 segment 文本以空格拼接为纯文字逐字稿;
        3. 异步写入 txt 文件;
        4. 同步写入 sqlite(失败仅记录日志,不抛异常)。
    """
    os.makedirs(output_dir, exist_ok=True)
    output_path = os.path.join(output_dir, f"{aweme_id}_script.txt")

    # 拼接纯文字(每段之间加空格,跳过空文本)
    text_content = " ".join(seg.text for seg in segments if seg.text)

    async with aiofiles.open(output_path, "w", encoding="utf-8") as f:
        await f.write(text_content)

    # 同步写入 sqlite(失败不阻断主流程)
    try:
        from store.douyin_store import save_script_to_sqlite
        await save_script_to_sqlite(aweme_id, text_content)
    except Exception as e:
        utils.logger.error(f"[script_writer] 写入 sqlite 失败: {e}")

    utils.logger.info(
        f"[script_writer] 口播稿已生成: {output_path} ({len(text_content)} 字)"
    )
    return output_path
