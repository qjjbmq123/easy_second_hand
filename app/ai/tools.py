# -*- coding: utf-8 -*-
"""Agent 工具调用注册表：统一执行 + 记录 mcp_call_log。"""
import json
import time

from app.core.exceptions import MCPToolException
from app.db import database as db
from app.mcp_servers import tools as mcp_tools


def call_tool(name, params, user_id, trace_id):
    """执行 MCP 工具并落日志；失败抛 MCPToolException。"""
    func = getattr(mcp_tools, name, None)
    if func is None:
        raise MCPToolException("未注册的 MCP 工具: " + name)
    start = time.time()
    status = 0
    result = None
    try:
        result = func(**params)
    except Exception as e:
        status = 1
        result = {"success": False, "error_msg": str(e)}
    cost = int((time.time() - start) * 1000)
    try:
        summary = json.dumps(params, ensure_ascii=False, default=str)
    except Exception:
        summary = str(params)
    db.execute(
        "INSERT INTO mcp_call_log(trace_id, tool_name, caller_user_id, param_summary, cost_ms, status)"
        " VALUES(?,?,?,?,?,?)",
        (trace_id, name, user_id, summary[:200], cost, status),
    )
    if status == 1:
        raise MCPToolException(str(result.get("error_msg", "工具执行失败")))
    return result
