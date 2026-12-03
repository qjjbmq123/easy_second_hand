# -*- coding: utf-8 -*-
"""MinerU 结构化 PDF 解析扩展点。
需 `pip install mineru-open-sdk` 并在 .env 配置 MINERU_TOKEN。
未安装时由 kb_service 自动回退到 pypdf 纯文本提取。"""


def parse(file_path):
    """MinerU 解析。API 以官方 SDK 文档为准，此处保留接入点。"""
    try:
        from mineru_open_sdk import MineruClient  # noqa: F401
    except Exception as e:
        raise ImportError("mineru-open-sdk 未安装，走 pypdf 兜底: %s" % e)
    # TODO: 按官方 SDK 用法调用解析并返回全文文本
    raise NotImplementedError("请在 app/ai/mineru_client.py 中按官方 SDK 文档实现解析调用")
