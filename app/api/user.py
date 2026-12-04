# -*- coding: utf-8 -*-
"""用户与地址、配额接口。"""
from fastapi import APIRouter, Depends

from app.core import auth as auth_core
from app.core.response import ok
from app.services import quota_service, user_ai_service, user_service

router = APIRouter(prefix="/api/v1", tags=["user"])


@router.get("/user/info")
def get_info(current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.get_info(current_user["user_id"]))


@router.get("/user/ai_config")
def get_ai_config(current_user=Depends(auth_core.get_current_user)):
    return ok(user_ai_service.get_config(current_user["user_id"]))


@router.put("/user/ai_config")
def save_ai_config(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(user_ai_service.save_config(
        current_user["user_id"], body.get("provider"), body.get("api_key"),
        body.get("base_url"), body.get("model")), "AI 接入配置已保存")


@router.delete("/user/ai_config")
def clear_ai_config(current_user=Depends(auth_core.get_current_user)):
    return ok(user_ai_service.clear_config(current_user["user_id"]), "已清除账号 AI 配置")


@router.put("/user/info")
def put_info(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.update_info(
        current_user["user_id"], body.get("nickname"), body.get("avatar"),
        body.get("gender"), body.get("birthday"), body.get("email"), body.get("phone")))


@router.post("/user/password")
def change_password(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.change_password(current_user["user_id"],
                                           body.get("old_password"), body.get("new_password")),
              "密码已修改")


@router.get("/user/address")
def list_address(current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.list_address(current_user["user_id"]))


@router.post("/user/address")
def add_address(body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.add_address(
        current_user["user_id"], body.get("receiver_name"), body.get("phone"),
        body.get("province"), body.get("city"), body.get("district"), body.get("detail"),
        body.get("is_default", False)))


@router.put("/user/address/{address_id}")
def update_address(address_id: int, body: dict, current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.update_address(current_user["user_id"], address_id, **body))


@router.delete("/user/address/{address_id}")
def delete_address(address_id: int, current_user=Depends(auth_core.get_current_user)):
    return ok(user_service.delete_address(current_user["user_id"], address_id))


@router.get("/user/quota")
def quota(current_user=Depends(auth_core.get_current_user)):
    return ok(quota_service.get_quota(current_user["user_id"]))
