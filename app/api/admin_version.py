# -*- coding: utf-8 -*-
"""版本管理接口（管理员）。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import version_service

router = APIRouter(prefix="/api/v1", tags=["admin-version"])


@router.get("/admin/version/list")
def version_list(current_user=Depends(auth_core.require_super_admin)):
    return ok(version_service.list_versions())


@router.get("/version/current")
def current_version():
    """公开接口：当前版本与版本历史（供页面底部版本栏展示）。"""
    return ok(version_service.list_versions())


@router.post("/admin/version/rollback")
def version_rollback(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(version_service.rollback(body.get("version")), "已回退版本")


@router.post("/admin/version/update")
def version_update(current_user=Depends(auth_core.require_super_admin)):
    return ok(version_service.update_version(), "已更新到最新版本")
