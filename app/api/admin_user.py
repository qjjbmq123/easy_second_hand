# -*- coding: utf-8 -*-
"""用户管理、用量统计、控制台首页统计（客服/管理员）。"""
from fastapi import APIRouter, Depends, Request

from app import config
from app.core import auth as auth_core
from app.core.response import ok, paged
from app.db import database as db
from app.services import kb_service, user_service

router = APIRouter(prefix="/api/v1", tags=["admin-user"])


@router.get("/admin/user/list")
def list_users(keyword: str = "", page: int = 1, page_size: int = 20,
               current_user=Depends(auth_core.require_super_admin)):
    total, rows = user_service.admin_list_users(page, page_size, keyword)
    return ok(paged(total, page, page_size, rows))


@router.put("/admin/user/role/{user_id}")
def set_role(user_id: int, body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(user_service.admin_set_role(user_id, int(body.get("role") or 0)))


@router.post("/admin/user/reset_password")
def reset_password(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(user_service.admin_reset_password(int(body.get("user_id") or 0)), "密码已重置")


@router.post("/admin/user/delete")
def delete_user(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(user_service.admin_delete_user(int(body.get("user_id") or 0)), "账号已注销")


@router.post("/admin/user/reset_password")
def reset_password(body: dict, current_user=Depends(auth_core.require_super_admin)):
    return ok(user_service.admin_reset_password(int(body.get("user_id") or 0)), "密码已重置")


@router.get("/admin/usage/log")
def usage_log(user_id: int = None, page: int = 1, page_size: int = 20,
              current_user=Depends(auth_core.require_admin)):
    where, params = "", []
    if user_id:
        where = "WHERE user_id=?"
        params = [user_id]
    total = db.query_one("SELECT COUNT(*) AS c FROM ai_call_log " + where, tuple(params))["c"]
    rows = db.query_all(
        "SELECT * FROM ai_call_log " + where + " ORDER BY id DESC LIMIT ? OFFSET ?",
        tuple(params + [page_size, (page - 1) * page_size]))
    return ok(paged(total, page, page_size, rows))


@router.get("/admin/stats")
def stats(current_user=Depends(auth_core.require_admin)):
    return ok({
        "user_total": db.query_one("SELECT COUNT(*) AS c FROM user WHERE is_deleted=0")["c"],
        "goods_on_shelf": db.query_one("SELECT COUNT(*) AS c FROM goods WHERE status=3 AND is_deleted=0")["c"],
        "goods_wait_audit": db.query_one("SELECT COUNT(*) AS c FROM goods WHERE status=2 AND is_deleted=0")["c"],
        "order_total": db.query_one("SELECT COUNT(*) AS c FROM \"order\" WHERE is_deleted=0")["c"],
        "workorder_open": db.query_one("SELECT COUNT(*) AS c FROM workorder WHERE status IN (0,1) AND is_deleted=0")["c"],
        "kb_slice": kb_service.index_status()["slice_total"],
        "merchant_notify": db.query_one("SELECT COUNT(*) AS c FROM merchant_apply WHERE notify_admin=1")["c"],
        "ai_mode": config.AI_MODE,
    })
