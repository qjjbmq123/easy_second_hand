# -*- coding: utf-8 -*-
"""系统业务配置服务（密钥不入库）。"""
import json

from app import config
from app.ai import llm
from app.db import database as db


def get_all_config():
    """业务配置 + 运行时 AI 状态（密钥脱敏）。"""
    rows = db.query_all("SELECT cfg_key, cfg_value FROM system_config")
    cfg = {}
    for r in rows:
        try:
            cfg[r["cfg_key"]] = json.loads(r["cfg_value"])
        except Exception:
            cfg[r["cfg_key"]] = r["cfg_value"]
    cfg["ai_runtime"] = {
        "ai_mode": config.AI_MODE,
        "llm_provider": config.LLM_PROVIDER,
        "dashscope_model": config.DASHSCOPE_MODEL,
        "ollama_model": config.OLLAMA_MODEL,
        "dashscope_key_set": bool(config.DASHSCOPE_API_KEY),
        "tavily_key_set": bool(config.TAVILY_API_KEY),
        "mineru_token_set": bool(config.MINERU_TOKEN),
    }
    return cfg


def set_config(key, value):
    db.execute(
        "INSERT INTO system_config(cfg_key, cfg_value) VALUES(?,?) "
        "ON CONFLICT(cfg_key) DO UPDATE SET cfg_value=excluded.cfg_value",
        (key, json.dumps(value, ensure_ascii=False)),
    )


def test_conn(target):
    """第三方服务连通性测试。"""
    target = (target or "").lower()
    try:
        if target == "dashscope":
            if not config.DASHSCOPE_API_KEY:
                return {"ok": False, "msg": "未配置 DASHSCOPE_API_KEY"}
            out = llm.chat("回复:ok", system="你是连通性测试助手")
            return {"ok": bool(out), "msg": "连通正常" if out else "调用失败"}
        if target == "ollama":
            out = llm.chat("回复:ok", system="连通性测试")
            return {"ok": bool(out), "msg": "连通正常" if out else "调用失败（请确认 Ollama 已启动）"}
        if target == "tavily":
            if not config.TAVILY_API_KEY:
                return {"ok": False, "msg": "未配置 TAVILY_API_KEY"}
            hits = llm.market_search("iphone")
            return {"ok": True, "msg": "连通正常，返回 %d 条" % len(hits)}
        if target == "mineru":
            if not config.MINERU_TOKEN:
                return {"ok": False, "msg": "未配置 MINERU_TOKEN"}
            return {"ok": False, "msg": "MinerU SDK 未安装或未实现接入（当前走 pypdf 兜底）"}
        return {"ok": False, "msg": "未知目标: " + target}
    except Exception as e:
        return {"ok": False, "msg": "测试失败: " + str(e)}
