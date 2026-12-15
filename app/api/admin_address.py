# -*- coding: utf-8 -*-
"""管理员收货地址管理接口（重编已有地址）。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import user_service

router = APIRouter(prefix="/api/v1", tags=["admin-address"])


@router.get("/admin/address/list")
def address_list(page: int = 1, page_size: int = 20, keyword: str = "",
                 current_user=Depends(auth_core.require_super_admin)):
    total, rows = user_service.admin_list_address(page, page_size, keyword)
    return ok({"total": total, "list": rows})


@router.put("/admin/address/{address_id}")
def address_update(address_id: int, body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(user_service.admin_update_address(
        address_id, body.get("receiver_name"), body.get("phone"), body.get("province"),
        body.get("city"), body.get("district"), body.get("detail")), "地址已更新")
