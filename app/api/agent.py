# -*- coding: utf-8 -*-
"""Agent 智能体 SSE 流式接口（统一入口）。"""
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.ai import chains
from app.core import auth as auth_core

router = APIRouter(prefix="/api/v1", tags=["agent"])


@router.get("/agent/stream")
def agent_stream(session_id: str = None, user_input: str = "", ai_mode: str = "auto",
                 extra_json: str = None, current_user=Depends(auth_core.get_current_user)):
    """SSE 长连接。EventSource 无法携带 Header，可用 ?token= 传 JWT。"""
    gen = chains.run_agent_stream(current_user["user_id"], session_id, user_input,
                                  ai_mode, extra_json)
    return StreamingResponse(
        gen,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no",
                 "Connection": "keep-alive"},
    )
