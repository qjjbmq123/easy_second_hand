# -*- coding: utf-8 -*-
"""认证接口。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import user_service

router = APIRouter(prefix="/api/v1", tags=["auth"])


@router.post("/auth/register")
def register(body: dict):
    return ok(user_service.register(body.get("username"), body.get("password"),
                                    body.get("nickname"), body.get("phone")), "注册成功")


@router.post("/auth/login")
def login(body: dict):
    return ok(user_service.login(body.get("username"), body.get("password")), "登录成功")


@router.post("/auth/forgot/user_reset")
def forgot_user_reset(body: dict):
    return ok(user_service.forgot_user_reset(body.get("username"), body.get("phone"),
                                             body.get("email"), body.get("new_password")),
              "密码已重置，请用新密码登录")


@router.post("/auth/forgot/admin_reset_request")
def forgot_admin_reset_request(body: dict):
    return ok(user_service.forgot_admin_reset_request(body.get("username"), body.get("phone"),
                                                      body.get("email")),
              "申请已提交，请等待管理员在用户管理中重置密码")


@router.post("/auth/logout")
def logout(current_user=Depends(auth_core.get_current_user)):
    # 服务端不做黑名单，依赖 token 过期；客户端清除 token
    return ok(None, "已退出登录")


@router.post("/auth/forgot/reset")
def forgot_user_reset(body: dict):
    return ok(user_service.forgot_user_reset(body.get("username"), body.get("phone"),
                                             body.get("email"), body.get("new_password")), "密码已重设")


@router.post("/auth/forgot/admin_reset")
def forgot_admin_reset(body: dict):
    return ok(user_service.forgot_admin_reset_request(body.get("username"), body.get("phone"),
                                                      body.get("email")), "已提交管理员重置申请")
