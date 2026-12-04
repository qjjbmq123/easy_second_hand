# -*- coding: utf-8 -*-
"""商户入驻接口。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import merchant_service

router = APIRouter(prefix="/api/v1", tags=["merchant"])


@router.post("/merchant/apply")
def apply(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(merchant_service.apply(current_user["user_id"], body.get("shop_name")), "入驻申请已提交")


@router.get("/merchant/status")
def status(current_user=Depends(auth_core.get_current_user)):
    return ok(merchant_service.get_status(current_user["user_id"]))


@router.get("/admin/merchant/list")
def admin_list(status: int = None, page: int = 1, page_size: int = 50,
               current_user=Depends(auth_core.require_super_admin)):
    return ok(merchant_service.admin_list(status, page, page_size))


@router.post("/admin/merchant/audit")
def admin_audit(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(merchant_service.admin_audit(int(body.get("user_id") or 0), bool(body.get("approve"))), "已处理")
