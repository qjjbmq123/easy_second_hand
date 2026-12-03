# -*- coding: utf-8 -*-
"""账号级 AI 接入配置：各账号 API Key / 模型相互独立。"""
from app.db import database as db

PROVIDERS = ("dashscope", "openai", "ollama")


def _mask(key):
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return key[:4] + "****" + key[-4:]


def get_config(user_id):
    """返回脱敏后的账号配置。"""
    row = db.query_one("SELECT * FROM user_ai_config WHERE user_id=?", (user_id,))
    if not row:
        return {"configured": False, "provider": "dashscope", "api_key": "",
                "api_key_set": False, "base_url": "", "model": ""}
    api_key = row["api_key"] or ""
    return {
        "configured": bool(api_key or (row["provider"] == "ollama" and row["model"])),
        "provider": row["provider"] or "dashscope",
        "api_key": _mask(api_key),
        "api_key_set": bool(api_key),
        "base_url": row["base_url"] or "",
        "model": row["model"] or "",
    }


def save_config(user_id, provider, api_key, base_url, model):
    provider = (provider or "dashscope").lower()
    if provider not in PROVIDERS:
        provider = "dashscope"
    api_key = (api_key or "").strip()
    # 前端留空 Key 表示不修改；无历史且留空则视为未设置
    if not api_key:
        existing = db.query_one("SELECT api_key FROM user_ai_config WHERE user_id=?", (user_id,))
        if existing:
            api_key = existing["api_key"] or ""
    db.execute(
        "INSERT INTO user_ai_config(user_id, provider, api_key, base_url, model, enabled)"
        " VALUES(?,?,?,?,?,1)"
        " ON CONFLICT(user_id) DO UPDATE SET provider=excluded.provider, api_key=excluded.api_key,"
        " base_url=excluded.base_url, model=excluded.model, enabled=1,"
        " update_time=datetime('now','localtime')",
        (user_id, provider, api_key, (base_url or "").strip(), (model or "").strip()))
    return get_config(user_id)


def clear_config(user_id):
    db.execute("DELETE FROM user_ai_config WHERE user_id=?", (user_id,))
    return get_config(user_id)


def resolve(user_id):
    """返回账号级有效配置供 llm.chat 覆盖全局；未配置/不可用返回空 dict。"""
    row = db.query_one("SELECT * FROM user_ai_config WHERE user_id=? AND enabled=1", (user_id,))
    if not row:
        return {}
    provider = row["provider"] or "dashscope"
    if not (row["api_key"] or (provider == "ollama" and row["model"])):
        return {}
    return {"provider": provider, "api_key": row["api_key"] or "",
            "base_url": row["base_url"] or "", "model": row["model"] or ""}
