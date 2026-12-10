# -*- coding: utf-8 -*-
"""订单交易服务（MVP 不做资金托管，仅记录业务状态）。"""
import json
import random
from datetime import datetime

from app.core.exceptions import BizException, ForbiddenException, NotFoundException
from app.core.response import paged
from app.db import database as db
from app.models.constants import GoodsStatus, OrderStatus
from app.services import audit_service

# 允许的状态流转
_ALLOWED = {
    OrderStatus.WAIT_PAY: [OrderStatus.WAIT_SEND, OrderStatus.CLOSED],
    OrderStatus.WAIT_SEND: [OrderStatus.WAIT_RECEIVE, OrderStatus.CLOSED],
    OrderStatus.WAIT_RECEIVE: [OrderStatus.COMPLETED, OrderStatus.REFUND_APPLY],
    OrderStatus.REFUND_APPLY: [OrderStatus.WAIT_RECEIVE, OrderStatus.CLOSED],
}


def _serialize(r):
    d = dict(r)
    if d.get("address_json"):
        try:
            d["address"] = json.loads(d["address_json"])
        except Exception:
            d["address"] = {}
    d.pop("address_json", None)
    g = db.query_one("SELECT title FROM goods WHERE id=?", (d.get("goods_id"),))
    d["goods_title"] = (g or {}).get("title") or ""
    return d


def create_order(buyer_id, goods_id, address_id):
    g = db.query_one("SELECT * FROM goods WHERE id=? AND is_deleted=0", (goods_id,))
    if not g:
        raise NotFoundException("商品不存在")
    if g["status"] != GoodsStatus.ON_SHELF:
        raise BizException("商品不在售或已下架", 400)
    if g["user_id"] == buyer_id:
        raise BizException("不能购买自己发布的商品", 400)
    addr = db.query_one("SELECT * FROM user_address WHERE id=? AND user_id=? AND is_deleted=0",
                        (address_id, buyer_id))
    if not addr:
        raise BizException("收货地址不存在", 400)
    active = db.query_one(
        "SELECT id FROM \"order\" WHERE goods_id=? AND status NOT IN (?,?,?) AND is_deleted=0",
        (goods_id, OrderStatus.COMPLETED, OrderStatus.CLOSED, OrderStatus.REFUND_APPLY))
    if active:
        raise BizException("该商品已有进行中的订单", 400)
    order_no = "ORD" + datetime.now().strftime("%Y%m%d%H%M%S") + str(random.randint(100, 999))
    address_json = json.dumps({
        "receiver_name": addr["receiver_name"], "phone": addr["phone"],
        "province": addr["province"], "city": addr["city"],
        "district": addr.get("district") or "", "detail": addr["detail"],
    }, ensure_ascii=False)
    oid = db.execute(
        "INSERT INTO \"order\"(buyer_id, seller_id, goods_id, order_no, pay_price, status, address_json)"
        " VALUES(?,?,?,?,?,?,?)",
        (buyer_id, g["user_id"], goods_id, order_no, g["price"], OrderStatus.WAIT_PAY, address_json))
    db.execute("UPDATE goods SET status=?, update_time=datetime('now','localtime') WHERE id=?",
               (GoodsStatus.SOLD_OUT, goods_id))
    return {"order_id": oid, "order_no": order_no, "status": OrderStatus.WAIT_PAY}


def list_orders(user_id, status=None, page=1, page_size=10):
    where = ["(buyer_id=? OR seller_id=?) AND is_deleted=0"]
    params = [user_id, user_id]
    if status is not None:
        where.append("status=?")
        params.append(int(status))
    where_sql = " AND ".join(where)
    total = db.query_one("SELECT COUNT(*) AS c FROM \"order\" WHERE " + where_sql, tuple(params))["c"]
    rows = db.query_all(
        "SELECT * FROM \"order\" WHERE " + where_sql + " ORDER BY id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    return paged(total, page, page_size, [_serialize(r) for r in rows])


def change_status(order_id, user_id, new_status, ip=None):
    o = db.query_one("SELECT * FROM \"order\" WHERE id=? AND is_deleted=0", (order_id,))
    if not o:
        raise NotFoundException("订单不存在")
    if user_id not in (o["buyer_id"], o["seller_id"]):
        raise ForbiddenException("无权操作该订单")
    if new_status not in _ALLOWED.get(o["status"], []):
        raise BizException("订单状态流转非法", 400)
    db.execute("UPDATE \"order\" SET status=?, update_time=datetime('now','localtime') WHERE id=?",
               (new_status, order_id))
    if new_status == OrderStatus.CLOSED:
        # 订单关闭，商品重新上架
        db.execute("UPDATE goods SET status=?, update_time=datetime('now','localtime') WHERE id=?",
                   (GoodsStatus.ON_SHELF, o["goods_id"]))
    audit_service.write(user_id, "订单状态变更", ip, "订单 %s -> 状态 %s" % (order_id, new_status))
    return {"ok": True}


def detail(order_id, user_id):
    o = db.query_one("SELECT * FROM \"order\" WHERE id=? AND is_deleted=0", (order_id,))
    if not o:
        raise NotFoundException("订单不存在")
    if user_id not in (o["buyer_id"], o["seller_id"]):
        raise ForbiddenException("无权查看该订单")
    d = _serialize(o)
    g = db.query_one("SELECT id, title, price, brand, model, status FROM goods WHERE id=?", (o["goods_id"],))
    d["goods"] = g or {}
    buyer = db.query_one("SELECT id, username, nickname, avatar FROM user WHERE id=?", (o["buyer_id"],))
    seller = db.query_one("SELECT id, username, nickname, avatar FROM user WHERE id=?", (o["seller_id"],))
    d["buyer"] = buyer or {}
    d["seller"] = seller or {}
    return d


def refund_apply(order_id, user_id, reason, after_sale_type="refund", ip=None):
    o = db.query_one("SELECT * FROM \"order\" WHERE id=? AND is_deleted=0", (order_id,))
    if not o:
        raise NotFoundException("订单不存在")
    if user_id not in (o["buyer_id"], o["seller_id"]):
        raise ForbiddenException("无权操作该订单")
    atype = after_sale_type if after_sale_type in ("refund", "warranty") else "refund"
    db.execute("UPDATE \"order\" SET status=?, refund_reason=?, after_sale_type=?,"
               " update_time=datetime('now','localtime') WHERE id=?",
               (OrderStatus.REFUND_APPLY, reason or "", atype, order_id))
    audit_service.write(user_id, "申请售后", ip,
                        "订单 %s 售后类型 %s 原因: %s" % (order_id, atype, reason or ""))
    return {"ok": True}
