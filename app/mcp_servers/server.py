# -*- coding: utf-8 -*-
"""可选：FastMCP 独立进程服务。
安装：pip install fastmcp
启动：python -m app.mcp_servers.server
默认情况下系统通过 app/ai/tools.py 直接调用工具，无需启动本服务。"""
from app.mcp_servers import tools as t

try:
    from fastmcp import FastMCP
    _HAS = True
except Exception:  # pragma: no cover
    FastMCP = None
    _HAS = False


def build_server():
    if not _HAS:
        raise RuntimeError("fastmcp 未安装")
    mcp = FastMCP("easy_second_hand_tools")
    mcp.tool()(t.kb_retrieve_tool)
    mcp.tool()(t.mineru_parse_pdf_tool)
    mcp.tool()(t.market_search_tool)
    mcp.tool()(t.risk_detect_text_tool)
    mcp.tool()(t.dispute_parse_evidence_tool)
    mcp.tool()(t.rule_retrieve_tool)
    mcp.tool()(t.usage_stat_query_tool)
    return mcp


if __name__ == "__main__":
    build_server().run()
