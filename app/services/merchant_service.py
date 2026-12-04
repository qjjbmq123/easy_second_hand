# -*- coding: utf-8 -*-
"""商户入驻服务：申请、状态查询、管理员审核。"""
from app.core.exceptions import BizException, NotFoundException
from app.db import database as db

MERCHANT_NONE = 0
MERCHANT_PENDING = 1
MERCHANT_APPROVED = 2

MERCHANT_STATUS_LABELS = {0: "未入驻", 1: "待审核", 2: "已认证"}


def apply(user_id, shop_name):
    shop_name = (shop_name or "").strip()
    if not shop_name:
        raise BizException("请填写店铺名称", 400)
    user = db.query_one("SELECT merchant_status FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    if user["merchant_status"] == MERCHANT_APPROVED:
        raise BizException("您已是认证商户", 400)
    db.execute("UPDATE user SET shop_name=?, merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
               (shop_name, MERCHANT_PENDING, user_id))
    return get_status(user_id)


def get_status(user_id):
    user = db.query_one("SELECT shop_name, merchant_status FROM user WHERE id=?", (user_id,))
    return {"shop_name": (user or {}).get("shop_name") or "",
            "merchant_status": (user or {}).get("merchant_status") or 0}


def admin_list(status=None, page=1, page_size=50):
    where = ["(shop_name != '' OR merchant_status != 0)"]
    params = []
    if status is not None:
        where.append("merchant_status=?")
        params.append(int(status))
    rows = db.query_all(
        "SELECT id, username, nickname, shop_name, merchant_status, create_time FROM user WHERE "
        + " AND ".join(where) + " ORDER BY merchant_status ASC, id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    return rows


def admin_audit(user_id, approve):
    user = db.query_one("SELECT id FROM user WHERE id=? AND is_deleted=0", (user_id,))
    if not user:
        raise NotFoundException("用户不存在")
    status = MERCHANT_APPROVED if approve else MERCHANT_NONE
    db.execute("UPDATE user SET merchant_status=?, update_time=datetime('now','localtime') WHERE id=?",
               (status, user_id))
    return {"user_id": user_id, "merchant_status": status}
