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


@router.post("/auth/logout")
def logout(current_user=Depends(auth_core.get_current_user)):
    # 服务端不做黑名单，依赖 token 过期；客户端清除 token
    return ok(None, "已退出登录")
