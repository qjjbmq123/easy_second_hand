# -*- coding: utf-8 -*-
"""商户入驻接口。"""
from fastapi import APIRouter, Depends, Request

from app.core import auth as auth_core
from app.core.response import ok
from app.services import merchant_service

router = APIRouter(prefix="/api/v1", tags=["merchant"])


@router.post("/merchant/apply")
async def apply(request: Request, current_user=Depends(auth_core.get_current_user)):
    form = await request.form()
    shop_name = form.get("shop_name") or ""
    files = form.getlist("materials")
    return ok(merchant_service.apply(current_user["user_id"], shop_name, files), "入驻申请已提交")


@router.post("/merchant/appeal")
def appeal(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(merchant_service.appeal(current_user["user_id"], body.get("reason") or ""), "申诉已提交")


@router.get("/merchant/status")
def status(current_user=Depends(auth_core.get_current_user)):
    return ok(merchant_service.get_status(current_user["user_id"]))


@router.get("/admin/merchant/list")
def admin_list(status: int = None, current_user=Depends(auth_core.require_super_admin)):
    return ok(merchant_service.admin_list(status))


@router.post("/admin/merchant/audit")
def admin_audit(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(merchant_service.admin_audit(int(body.get("user_id") or 0),
                                           body.get("action"), body.get("reason") or ""), "已处理")


@router.post("/admin/merchant/read")
def admin_read(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(merchant_service.mark_read(int(body.get("user_id") or 0)))
