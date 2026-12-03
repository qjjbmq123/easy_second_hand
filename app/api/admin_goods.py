# -*- coding: utf-8 -*-
"""商品审核后台接口（客服/管理员）。"""
from fastapi import APIRouter, Depends, Request

from app.core import auth as auth_core
from app.core.response import ok
from app.services import goods_service

router = APIRouter(prefix="/api/v1", tags=["admin-goods"])


def _ip(request):
    return request.client.host if request.client else None


@router.get("/admin/goods/list")
def admin_list(status: int = None, page: int = 1, page_size: int = 20,
               current_user=Depends(auth_core.require_admin)):
    return ok(goods_service.admin_list(status, page, page_size))


@router.post("/admin/goods/audit/{goods_id}")
def audit(goods_id: int, body: dict, request: Request,
          current_user=Depends(auth_core.require_admin)):
    return ok(goods_service.audit(goods_id, body.get("audit_result"),
                                  body.get("reject_reason"),
                                  current_user["user_id"], _ip(request)))
