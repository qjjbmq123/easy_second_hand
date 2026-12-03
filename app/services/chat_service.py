# -*- coding: utf-8 -*-
"""私聊沟通与风控服务。"""
from app import config
from app.ai import llm, mock_ai
from app.core import security
from app.core.exceptions import NotFoundException
from app.core.response import paged
from app.db import database as db
from app.models.constants import MsgType
from app.services import user_ai_service


def send_msg(from_uid, to_uid, msg_type, content):
    """发送消息：风险仅标记，不拦截发送。"""
    other = db.query_one("SELECT id FROM user WHERE id=? AND is_deleted=0", (to_uid,))
    if not other:
        raise NotFoundException("接收用户不存在")
    flag, tags = security.detect_risk(content if msg_type == MsgType.TEXT else "")
    mid = db.execute(
        "INSERT INTO chat_message(from_uid, to_uid, msg_type, content, risk_flag, risk_tags)"
        " VALUES(?,?,?,?,?,?)",
        (from_uid, to_uid, msg_type, content, flag, tags),
    )
    return {"id": mid, "risk_flag": flag, "risk_tags": tags}


def history(user_a, user_b, page=1, page_size=20):
    total = db.query_one(
        "SELECT COUNT(*) AS c FROM chat_message WHERE (from_uid=? AND to_uid=?) OR (from_uid=? AND to_uid=?)",
        (user_a, user_b, user_b, user_a))["c"]
    rows = db.query_all(
        "SELECT * FROM chat_message WHERE (from_uid=? AND to_uid=?) OR (from_uid=? AND to_uid=?)"
        " ORDER BY id DESC LIMIT ? OFFSET ?",
        (user_a, user_b, user_b, user_a, page_size, (page - 1) * page_size))
    rows.reverse()
    # 查看历史即把对方发来的消息标记为已读
    db.execute(
        "UPDATE chat_message SET is_read=1 WHERE from_uid=? AND to_uid=? AND is_read=0",
        (user_b, user_a))
    return paged(total, page, page_size, rows)


def contacts(user_id):
    """会话列表：与我聊过天的用户（按最近消息排序）+ 最后一条消息 + 未读数。"""
    rows = db.query_all(
        "SELECT * FROM chat_message WHERE from_uid=? OR to_uid=? ORDER BY id DESC",
        (user_id, user_id))
    seen, out = set(), []
    for m in rows:
        other = m["to_uid"] if m["from_uid"] == user_id else m["from_uid"]
        if other in seen:
            continue
        seen.add(other)
        u = db.query_one("SELECT id, nickname, avatar FROM user WHERE id=? AND is_deleted=0", (other,))
        unread = db.query_one(
            "SELECT COUNT(*) AS c FROM chat_message WHERE from_uid=? AND to_uid=? AND is_read=0",
            (other, user_id))["c"]
        out.append({
            "user_id": other,
            "nickname": (u or {}).get("nickname") or ("用户" + str(other)),
            "avatar": (u or {}).get("avatar"),
            "last_msg": m["content"],
            "last_time": m["create_time"],
            "from_me": m["from_uid"] == user_id,
            "unread_count": unread,
        })
    return out


def unread_total(user_id):
    return db.query_one(
        "SELECT COUNT(*) AS c FROM chat_message WHERE to_uid=? AND is_read=0", (user_id,))["c"]


def ai_assist(user_id, scene, user_input):
    """聊天 AI 辅助话术：结果回填输入框，禁止自动发送。"""
    text = ""
    ucfg = user_ai_service.resolve(user_id)
    if llm.is_real_available(ucfg):
        prompt = ("请为二手交易聊天生成一句%s话术，场景输入：%s。只输出话术本身。" %
                  ("买家提问" if scene == "ask" else "卖家应答", user_input or ""))
        text = llm.chat(prompt, user_cfg=ucfg)
    if not text:
        text = mock_ai.chat_assist(scene, user_input)
    return {"content": text}
