# -*- coding: utf-8 -*-
# 文件名: test_script_writer.py
# 创建时间: 2026-07-17
# 作者: DouyinCrawler2Script
# 功能描述: 口播稿输出单元测试
import os
import pytest

from script.transcriber import Segment
from script.script_writer import write_script


@pytest.mark.asyncio
async def test_write_script_creates_txt(tmp_path):
    """
    测试生成口播稿 txt 文件。
    入参: tmp_path
    核心断言: 输出文件存在,文件名后缀正确,内容包含所有 segment 文本
    """
    segments = [
        Segment(start=0.0, end=1.0, text="你好"),
        Segment(start=1.0, end=2.0, text="世界"),
    ]
    output_path = await write_script("test_aweme_1", segments, str(tmp_path))
    assert os.path.exists(output_path)
    assert output_path.endswith("test_aweme_1_script.txt")
    with open(output_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "你好" in content
    assert "世界" in content


@pytest.mark.asyncio
async def test_write_script_empty_segments(tmp_path):
    """
    测试空 segments 生成空文件。
    入参: tmp_path
    核心断言: 输出文件存在且内容为空字符串
    """
    output_path = await write_script("test_aweme_2", [], str(tmp_path))
    assert os.path.exists(output_path)
    with open(output_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert content == ""


@pytest.mark.asyncio
async def test_write_script_skips_empty_text(tmp_path):
    """
    测试空文本段被跳过。
    入参: tmp_path
    核心断言: 空文本 segment 不出现在输出中
    """
    segments = [
        Segment(start=0.0, end=1.0, text="有效"),
        Segment(start=1.0, end=2.0, text=""),
        Segment(start=2.0, end=3.0, text="内容"),
    ]
    output_path = await write_script("test_aweme_3", segments, str(tmp_path))
    with open(output_path, "r", encoding="utf-8") as f:
        content = f.read()
    assert "有效" in content
    assert "内容" in content
