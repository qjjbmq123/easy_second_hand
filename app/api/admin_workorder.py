# -*- coding: utf-8 -*-
"""纠纷工单后台接口（客服/管理员）。"""
from fastapi import APIRouter, Depends, Request

from app.core import auth as auth_core
from app.core.response import ok
from app.services import workorder_service

router = APIRouter(prefix="/api/v1", tags=["admin-workorder"])


def _ip(request):
    return request.client.host if request.client else None


@router.get("/admin/workorder/list")
def admin_list(status: int = None, page: int = 1, page_size: int = 20,
               current_user=Depends(auth_core.require_admin)):
    return ok(workorder_service.admin_list(status, page, page_size))


@router.post("/admin/workorder/summary/{wo_id}")
def summary(wo_id: int, request: Request, current_user=Depends(auth_core.require_admin)):
    return ok(workorder_service.gen_ai_summary(wo_id, current_user["user_id"], _ip(request)))


@router.post("/admin/workorder/close/{wo_id}")
def close(wo_id: int, body: dict, request: Request, current_user=Depends(auth_core.require_admin)):
    return ok(workorder_service.close(wo_id, body.get("close_result"),
                                      current_user["user_id"], _ip(request)))
