# -*- coding: utf-8 -*-
"""纠纷工单辅助处理服务。AI 摘要仅供客服参考，不自动判责。"""
from app import config
from app.ai import llm, mock_ai
from app.core.exceptions import BizException, ForbiddenException, NotFoundException
from app.core.response import paged
from app.db import database as db
from app.models.constants import MsgType, WorkOrderStatus
from app.services import audit_service, kb_service, user_ai_service
from app.utils import file_helper


def submit(user_id, order_id, goods_id, description, files):
    if not description or not description.strip():
        raise BizException("请填写纠纷描述", 400)
    oid = order_id if order_id else None
    if oid:
        o = db.query_one("SELECT * FROM \"order\" WHERE id=? AND is_deleted=0", (oid,))
        if not o:
            raise NotFoundException("关联订单不存在")
        if user_id not in (o["buyer_id"], o["seller_id"]):
            raise ForbiddenException("无权就他人订单发起工单")
    gid = goods_id if goods_id else None
    if gid:
        g = db.query_one("SELECT id FROM goods WHERE id=? AND is_deleted=0", (gid,))
        if not g:
            raise NotFoundException("被举报商品不存在")
    wid = db.execute(
        "INSERT INTO workorder(user_id, order_id, goods_id, description, status) VALUES(?,?,?,?,?)",
        (user_id, oid, gid, description.strip(), WorkOrderStatus.WAIT_HANDLE))
    for f in (files or []):
        path = file_helper.save_evidence(f)
        db.execute("INSERT INTO workorder_attachment(workorder_id, file_path) VALUES(?,?)", (wid, path))
    return {"workorder_id": wid}


def user_list(user_id, page=1, page_size=10):
    total = db.query_one("SELECT COUNT(*) AS c FROM workorder WHERE user_id=? AND is_deleted=0",
                         (user_id,))["c"]
    rows = db.query_all(
        "SELECT id, order_id, description, status, close_result, create_time FROM workorder"
        " WHERE user_id=? AND is_deleted=0 ORDER BY id DESC LIMIT ? OFFSET ?",
        (user_id, page_size, (page - 1) * page_size))
    return paged(total, page, page_size, rows)


def admin_list(status=None, page=1, page_size=20):
    cond = "w.is_deleted=0"
    params = []
    if status is not None:
        cond += " AND w.status=?"
        params.append(int(status))
    total = db.query_one("SELECT COUNT(*) AS c FROM workorder w WHERE " + cond, tuple(params))["c"]
    rows = db.query_all(
        "SELECT w.*, u.nickname AS user_nickname FROM workorder w"
        " LEFT JOIN user u ON u.id=w.user_id WHERE " + cond + " ORDER BY w.id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    for r in rows:
        r["attachments"] = db.query_all(
            "SELECT file_path FROM workorder_attachment WHERE workorder_id=?", (r["id"],))
    return paged(total, page, page_size, rows)


def gen_ai_summary(workorder_id, operator_user_id, ip=None):
    wo = db.query_one("SELECT * FROM workorder WHERE id=? AND is_deleted=0", (workorder_id,))
    if not wo:
        raise NotFoundException("工单不存在")
    # 关联聊天记录
    chat_text = ""
    if wo.get("order_id"):
        o = db.query_one("SELECT * FROM \"order\" WHERE id=?", (wo["order_id"],))
        if o:
            msgs = db.query_all(
                "SELECT * FROM chat_message WHERE (from_uid=? AND to_uid=?) OR (from_uid=? AND to_uid=?)"
                " ORDER BY id LIMIT 200",
                (o["buyer_id"], o["seller_id"], o["seller_id"], o["buyer_id"]))
            chat_text = "\n".join(
                ["%s: %s" % (m["from_uid"], m["content"]) for m in msgs if m["msg_type"] == MsgType.TEXT])
    # 举证 PDF 解析
    evidence_text = ""
    atts = db.query_all("SELECT file_path FROM workorder_attachment WHERE workorder_id=?", (workorder_id,))
    for a in atts:
        fp = a["file_path"] or ""
        if fp.lower().endswith(".pdf"):
            try:
                evidence_text += kb_service.parse_pdf(fp) + "\n"
            except Exception:
                pass
    summary = ""
    ucfg = user_ai_service.resolve(operator_user_id)
    if llm.is_real_available(ucfg):
        prompt = (
            "你是二手交易纠纷摘要助手，只整理材料，禁止判责。\n"
            "用户描述：%s\n聊天记录：%s\n举证材料：%s\n"
            "请输出：争议焦点、时间线、买家诉求、卖家说法、证据清单。" %
            (wo["description"], chat_text[:1000], evidence_text[:1000]))
        summary = llm.chat(prompt, system="你是纠纷摘要助手，只做信息整理，不判责。", user_cfg=ucfg)
    if not summary:
        summary = mock_ai.dispute_summary(wo["description"], chat_text, evidence_text)
    db.execute("UPDATE workorder SET ai_summary=?, status=?, update_time=datetime('now','localtime') WHERE id=?",
               (summary, WorkOrderStatus.PROCESSING, workorder_id))
    audit_service.write(operator_user_id, "工单AI摘要", ip, "工单 %s 生成 AI 摘要" % workorder_id)
    return {"ai_summary": summary}


def close(workorder_id, close_result, operator_user_id, ip=None):
    wo = db.query_one("SELECT * FROM workorder WHERE id=? AND is_deleted=0", (workorder_id,))
    if not wo:
        raise NotFoundException("工单不存在")
    if not close_result or not close_result.strip():
        raise BizException("请填写结案处理结果", 400)
    db.execute("UPDATE workorder SET status=?, close_result=?, update_time=datetime('now','localtime') WHERE id=?",
               (WorkOrderStatus.CLOSED, close_result.strip(), workorder_id))
    audit_service.write(operator_user_id, "工单结案", ip, "工单 %s 结案" % workorder_id)
    return {"ok": True}
