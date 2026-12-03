# -*- coding: utf-8 -*-
"""纠纷工单接口（C 端）。"""
from fastapi import APIRouter, Depends, Request

from app.core import auth as auth_core
from app.core.response import ok
from app.services import workorder_service

router = APIRouter(prefix="/api/v1", tags=["workorder"])


@router.post("/workorder/submit")
async def submit(request: Request, current_user=Depends(auth_core.get_current_user)):
    form = await request.form()
    order_id = int(form.get("order_id")) if form.get("order_id") else None
    goods_id = int(form.get("goods_id")) if form.get("goods_id") else None
    description = form.get("description") or ""
    files = form.getlist("attach_files")
    return ok(workorder_service.submit(current_user["user_id"], order_id, goods_id,
                                       description, files))


@router.get("/workorder/my")
def my_workorders(page: int = 1, page_size: int = 10,
                  current_user=Depends(auth_core.get_current_user)):
    return ok(workorder_service.user_list(current_user["user_id"], page, page_size))
