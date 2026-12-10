# -*- coding: utf-8 -*-
"""订单接口。"""
from fastapi import APIRouter, Depends, Request

from app.core import auth as auth_core
from app.core.response import ok
from app.services import order_service

router = APIRouter(prefix="/api/v1", tags=["order"])


def _ip(request):
    return request.client.host if request.client else None


@router.post("/order/create")
def create(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(order_service.create_order(current_user["user_id"],
                                         int(body.get("goods_id") or 0),
                                         int(body.get("address_id") or 0)))


@router.get("/order/list")
def list_orders(status: int = None, page: int = 1, page_size: int = 10,
                current_user=Depends(auth_core.get_current_user)):
    return ok(order_service.list_orders(current_user["user_id"], status, page, page_size))


@router.get("/order/detail/{order_id}")
def order_detail(order_id: int, current_user=Depends(auth_core.get_current_user)):
    return ok(order_service.detail(order_id, current_user["user_id"]))


@router.put("/order/status/{order_id}")
def change_status(order_id: int, body: dict, request: Request,
                  current_user=Depends(auth_core.get_current_user)):
    return ok(order_service.change_status(order_id, current_user["user_id"],
                                          int(body.get("status") or 0), _ip(request)))


@router.post("/order/refund/apply")
def refund_apply(body: dict, request: Request, current_user=Depends(auth_core.get_current_user)):
    return ok(order_service.refund_apply(int(body.get("order_id") or 0),
                                         current_user["user_id"],
                                         body.get("refund_reason"),
                                         body.get("after_sale_type") or "refund",
                                         _ip(request)))
