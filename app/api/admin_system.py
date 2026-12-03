# -*- coding: utf-8 -*-
"""系统配置 & 连通性测试（仅管理员）。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import config_service

router = APIRouter(prefix="/api/v1", tags=["admin-system"])


@router.get("/admin/system/config")
def get_config(current_user=Depends(auth_core.require_super_admin)):
    return ok(config_service.get_all_config())


@router.put("/admin/system/config")
def set_config(body: dict, current_user=Depends(auth_core.require_super_admin)):
    for k, v in body.items():
        if k != "ai_runtime":
            config_service.set_config(k, v)
    return ok(None, "配置已更新")


@router.post("/admin/system/test_conn")
def test_conn(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(config_service.test_conn(body.get("test_target")))
