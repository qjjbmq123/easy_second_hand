# -*- coding: utf-8 -*-
"""JWT 与密码工具、鉴权依赖项。"""
import hashlib
import hmac
import time

from fastapi import Depends, Request
from fastapi.security.utils import get_authorization_scheme_param

from app import config
from app.core.exceptions import AuthException, ForbiddenException
from app.db import database as db
from app.models.constants import UserRole

try:
    import jwt  # PyJWT
except Exception:  # pragma: no cover
    jwt = None

try:
    import bcrypt
    _HAS_BCRYPT = True
except Exception:  # pragma: no cover
    _HAS_BCRYPT = False


class PasswordUtil:
    """bcrypt 优先，缺省时使用 PBKDF2 兜底，均不存明文。"""

    @staticmethod
    def hash_password(raw):
        if _HAS_BCRYPT:
            return "bcrypt$" + bcrypt.hashpw(raw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        salt = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]
        dk = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt.encode("utf-8"), 100000)
        return "pbkdf2$" + salt + "$" + dk.hex()

    @staticmethod
    def verify_password(raw, stored):
        if not stored:
            return False
        if stored.startswith("bcrypt$") and _HAS_BCRYPT:
            try:
                return bcrypt.checkpw(raw.encode("utf-8"), stored[len("bcrypt$"):].encode("utf-8"))
            except Exception:
                return False
        if stored.startswith("pbkdf2$"):
            try:
                _, salt, hx = stored.split("$")
                dk = hashlib.pbkdf2_hmac("sha256", raw.encode("utf-8"), salt.encode("utf-8"), 100000)
                return hmac.compare_digest(dk.hex(), hx)
            except Exception:
                return False
        return False


class JwtUtil:
    @staticmethod
    def create_token(user_id, role, expire_days=None):
        expire_days = expire_days if expire_days is not None else config.TOKEN_EXPIRE_DAYS
        payload = {
            "user_id": user_id,
            "role": role,
            "exp": int(time.time()) + expire_days * 86400,
            "iat": int(time.time()),
        }
        if jwt is None:
            raise AuthException("PyJWT 未安装")
        return jwt.encode(payload, config.SECRET_KEY, algorithm="HS256")

    @staticmethod
    def verify_token(token):
        if jwt is None:
            raise AuthException()
        try:
            return jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
        except Exception:
            raise AuthException()


def get_current_user(request: Request):
    """FastAPI 依赖：解析 Bearer Token（SSE 场景兼容 ?token= 传参），返回用户对象。"""
    authorization = request.headers.get("Authorization", "")
    scheme, token = get_authorization_scheme_param(authorization)
    if scheme.lower() != "bearer" or not token:
        token = request.query_params.get("token", "")
    if not token:
        raise AuthException()
    payload = JwtUtil.verify_token(token)
    user = db.query_one(
        "SELECT id, username, nickname, avatar, role FROM user WHERE id=? AND is_deleted=0",
        (payload["user_id"],),
    )
    if not user:
        raise AuthException("用户不存在或已禁用")
    return {
        "user_id": user["id"],
        "username": user["username"],
        "nickname": user["nickname"],
        "avatar": user["avatar"],
        "role": user["role"],
    }


def get_optional_user(request: Request):
    """可选鉴权：有有效 token 返回用户对象，否则返回 None（不抛 401）。"""
    authorization = request.headers.get("Authorization", "")
    scheme, token = get_authorization_scheme_param(authorization)
    if scheme.lower() != "bearer" or not token:
        token = request.query_params.get("token", "")
    if not token:
        return None
    try:
        payload = JwtUtil.verify_token(token)
    except Exception:
        return None
    user = db.query_one(
        "SELECT id, username, nickname, avatar, role FROM user WHERE id=? AND is_deleted=0",
        (payload["user_id"],),
    )
    if not user:
        return None
    return {
        "user_id": user["id"],
        "username": user["username"],
        "nickname": user["nickname"],
        "avatar": user["avatar"],
        "role": user["role"],
    }


def require_admin(current_user=Depends(get_current_user)):
    """客服 / 管理员。"""
    if current_user["role"] < UserRole.CUSTOMER_SERVICE:
        raise ForbiddenException("普通用户无权访问运营控制台")
    return current_user


def require_super_admin(current_user=Depends(get_current_user)):
    """仅管理员。"""
    if current_user["role"] != UserRole.ADMIN:
        raise ForbiddenException("仅管理员可执行此操作")
    return current_user
