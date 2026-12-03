# -*- coding: utf-8 -*-
"""聊天消息接口。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import chat_service

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post("/chat/send")
def send(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(chat_service.send_msg(
        current_user["user_id"], int(body.get("to_user_id") or 0),
        int(body.get("msg_type") or 0), body.get("content") or ""))


@router.get("/chat/history")
def history(other_user_id: int, page: int = 1, page_size: int = 20,
            current_user=Depends(auth_core.get_current_user)):
    return ok(chat_service.history(current_user["user_id"], other_user_id, page, page_size))


@router.get("/chat/contacts")
def contacts(current_user=Depends(auth_core.get_current_user)):
    return ok(chat_service.contacts(current_user["user_id"]))


@router.get("/chat/unread")
def unread(current_user=Depends(auth_core.get_current_user)):
    return ok({"unread": chat_service.unread_total(current_user["user_id"])})


@router.post("/chat/ai_assist")
def ai_assist(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(chat_service.ai_assist(current_user["user_id"],
                                     body.get("scene"), body.get("user_input")))
